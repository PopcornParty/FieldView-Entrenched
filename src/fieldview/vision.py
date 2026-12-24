"""Vision pipeline: capture, detection, tracking, OCR, team classification."""
from __future__ import annotations

import logging
import time
import traceback
from collections import deque
from dataclasses import dataclass, field
from typing import Optional

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal

from .config import DetectionSettings

log = logging.getLogger("fieldview.vision")


@dataclass
class TrackedPlayer:
    x1: int
    y1: int
    x2: int
    y2: int
    track_id: Optional[int]
    confidence: float
    team: str = "UNKNOWN"
    name: str = ""
    velocity: tuple[float, float] = (0.0, 0.0)
    speed: float = 0.0
    direction: str = ""
    age: int = 0
    history: deque = field(default_factory=lambda: deque(maxlen=24))

    @property
    def center(self) -> tuple[int, int]:
        return ((self.x1 + self.x2) // 2, (self.y1 + self.y2) // 2)

    @property
    def width(self) -> int:
        return self.x2 - self.x1

    @property
    def height(self) -> int:
        return self.y2 - self.y1


class VisionWorker(QThread):
    frame_ready = Signal(object, list, float, str)
    status = Signal(str)
    resource_update = Signal(float, float)

    def __init__(self, settings: DetectionSettings, model_path: str):
        super().__init__()
        self.settings = settings
        self.model_path = model_path
        self._stop = False
        self._ocr = None
        self._last_ocr: dict[int, float] = {}
        self._tracks: dict[int, TrackedPlayer] = {}
        self._frame_count = 0

    def stop(self) -> None:
        self._stop = True

    def _load_ocr(self):
        if self._ocr is not None:
            return True
        try:
            from rapidocr_onnxruntime import RapidOCR
            self._ocr = RapidOCR()
            return True
        except Exception as e:
            log.warning("OCR unavailable: %s", e)
            self.status.emit("OCR unavailable — continuing without name recognition.")
            return False

    def _read_name(self, frame: np.ndarray, box: tuple[int, int, int, int], track_id: Optional[int]) -> str:
        if not self.settings.ocr_enabled or not self._load_ocr():
            return ""
        if track_id is not None:
            last = self._last_ocr.get(track_id, 0)
            if time.time() - last < self.settings.ocr_interval:
                return self._tracks.get(track_id, TrackedPlayer(0, 0, 0, 0, None, 0)).name

        x1, y1, x2, y2 = box
        h, w = frame.shape[:2]
        head_h = max(28, int((y2 - y1) * 0.32))
        top = max(0, y1 - head_h)
        bottom = min(h, y1 + 4)
        left = max(0, x1 - 16)
        right = min(w, x2 + 16)
        crop = frame[top:bottom, left:right]
        if crop.size < 100:
            return ""

        try:
            result, _ = self._ocr(crop)
            if track_id is not None:
                self._last_ocr[track_id] = time.time()
            if result:
                texts = [str(item[1]) for item in result if len(item) > 1]
                name = " ".join(texts).strip()[:32]
                return name if len(name) > 1 else ""
        except Exception as e:
            log.debug("OCR failed: %s", e)
        return ""

    @staticmethod
    def _classify_team(frame: np.ndarray, box: tuple[int, int, int, int], threshold: float) -> str:
        x1, y1, x2, _ = box
        h, w = frame.shape[:2]
        y0 = max(0, y1 - 36)
        y1c = max(y0 + 1, y1 - 2)
        x0 = max(0, x1)
        x1c = min(w, x2)
        patch = frame[y0:y1c, x0:x1c]
        if patch.size < 50:
            return "UNKNOWN"

        hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
        masks = {
            "FRIEND": cv2.inRange(hsv, (36, 70, 70), (90, 255, 255)),
            "OPPONENT": cv2.bitwise_or(
                cv2.inRange(hsv, (0, 80, 70), (12, 255, 255)),
                cv2.inRange(hsv, (168, 80, 70), (180, 255, 255)),
            ),
            "UNCERTAIN": cv2.inRange(hsv, (95, 60, 60), (140, 255, 255)),
        }
        area = patch.shape[0] * patch.shape[1]
        scores = {k: int(np.count_nonzero(m)) / max(1, area) for k, m in masks.items()}
        best = max(scores, key=scores.get)
        return best if scores[best] > threshold else "UNKNOWN"

    def _update_kinematics(self, player: TrackedPlayer, dt: float) -> None:
        cx, cy = player.center
        player.history.append((cx, cy, time.perf_counter()))
        if len(player.history) < 2 or dt <= 0:
            player.velocity = (0.0, 0.0)
            player.speed = 0.0
            player.direction = ""
            return

        (x0, y0, t0), (x1, y1, t1) = player.history[-2], player.history[-1]
        elapsed = max(0.001, t1 - t0)
        vx = (x1 - x0) / elapsed
        vy = (y1 - y0) / elapsed
        player.velocity = (vx, vy)
        player.speed = float(np.hypot(vx, vy))

        if player.speed < 8:
            player.direction = "STATIONARY"
        else:
            angle = np.degrees(np.arctan2(-vy, vx))
            if -22.5 <= angle < 22.5:
                player.direction = "E"
            elif 22.5 <= angle < 67.5:
                player.direction = "NE"
            elif 67.5 <= angle < 112.5:
                player.direction = "N"
            elif 112.5 <= angle < 157.5:
                player.direction = "NW"
            elif abs(angle) >= 157.5:
                player.direction = "W"
            elif -157.5 <= angle < -112.5:
                player.direction = "SW"
            elif -112.5 <= angle < -67.5:
                player.direction = "S"
            else:
                player.direction = "SE"

    def run(self) -> None:
        camera = None
        model = None
        try:
            self.status.emit(f"Loading model: {self.model_path}")
            from ultralytics import YOLO
            model = YOLO(self.model_path)
            try:
                model.to("cuda")
                self.status.emit("Model loaded on CUDA")
            except Exception:
                self.status.emit("CUDA unavailable — running on CPU")

            import dxcam
            camera = dxcam.create(output_color="BGR")
            camera.start(target_fps=30, video_mode=True)
            self.status.emit("LIVE • visible-screen detection active")

            prev_time = time.perf_counter()
            while not self._stop:
                t0 = time.perf_counter()
                frame = camera.get_latest_frame()
                if frame is None:
                    self.msleep(3)
                    continue

                results = model.track(
                    frame,
                    persist=True,
                    tracker="bytetrack.yaml",
                    classes=[0],
                    conf=self.settings.confidence,
                    iou=self.settings.iou,
                    imgsz=self.settings.imgsz,
                    max_det=self.settings.max_det,
                    verbose=False,
                )[0]

                now = time.perf_counter()
                dt = now - prev_time
                prev_time = now
                players: list[TrackedPlayer] = []
                active_ids: set[int] = set()

                if results.boxes is not None:
                    for box in results.boxes:
                        xyxy = box.xyxy[0].cpu().numpy().astype(int).tolist()
                        tid = int(box.id[0]) if box.id is not None else None
                        conf = float(box.conf[0]) if box.conf is not None else 0.0
                        team = self._classify_team(frame, tuple(xyxy), self.settings.team_color_threshold)
                        name = self._read_name(frame, tuple(xyxy), tid)

                        if tid is not None and tid in self._tracks:
                            p = self._tracks[tid]
                            p.x1, p.y1, p.x2, p.y2 = xyxy
                            p.confidence = conf
                            p.team = team
                            if name:
                                p.name = name
                            p.age += 1
                        else:
                            p = TrackedPlayer(*xyxy, tid, conf, team, name)
                            if tid is not None:
                                self._tracks[tid] = p

                        self._update_kinematics(p, dt)
                        if p.age >= self.settings.min_track_frames or tid is None:
                            players.append(p)
                        if tid is not None:
                            active_ids.add(tid)

                # prune lost tracks
                for tid in list(self._tracks):
                    if tid not in active_ids:
                        del self._tracks[tid]

                elapsed_ms = (time.perf_counter() - t0) * 1000
                fps = 1000.0 / max(1.0, elapsed_ms)
                self.frame_ready.emit(frame.shape, players, fps, f"{elapsed_ms:.0f} ms")
                self._frame_count += 1

        except Exception as e:
            self.status.emit(f"ERROR: {e}")
            log.exception("Vision worker failed")
            traceback.print_exc()
        finally:
            if camera is not None:
                try:
                    camera.stop()
                except Exception:
                    pass
            self.status.emit("Scanner stopped")
