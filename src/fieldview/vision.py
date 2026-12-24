"""Vision pipeline with gap-tolerant tracking, coordinate validation, and cooperative shutdown."""
from __future__ import annotations

import logging
import threading
import time
import traceback
from collections import deque
from dataclasses import dataclass, field
from typing import Optional

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal

from .config import DetectionSettings
from .tracking import compute_direction, valid_box as _valid_box

log = logging.getLogger("fieldview.vision")


def _valid_box(x1: int, y1: int, x2: int, y2: int, fw: int, fh: int) -> bool:
    return _valid_box(x1, y1, x2, y2, fw, fh)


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
    last_seen: float = field(default_factory=time.perf_counter)
    history: deque = field(default_factory=lambda: deque(maxlen=24))

    @property
    def center(self) -> tuple[int, int]:
        return ((self.x1 + self.x2) // 2, (self.y1 + self.y2) // 2)

    @property
    def width(self) -> int:
        return max(0, self.x2 - self.x1)

    @property
    def height(self) -> int:
        return max(0, self.y2 - self.y1)


@dataclass
class FrameMetrics:
    capture_ms: float = 0.0
    inference_ms: float = 0.0
    postprocess_ms: float = 0.0
    total_ms: float = 0.0
    players: int = 0


class VisionWorker(QThread):
    frame_ready = Signal(object, list, float, str, object)
    status = Signal(str)
    error = Signal(str)
    started_ok = Signal()

    def __init__(self, settings: DetectionSettings, model_path: str):
        super().__init__()
        self.settings = settings
        self.model_path = model_path
        self._stop_event = threading.Event()
        self._ocr = None
        self._last_ocr: dict[int, float] = {}
        self._tracks: dict[int, TrackedPlayer] = {}
        self._frame_count = 0
        self.metrics = FrameMetrics()
        self.last_error: Optional[str] = None

    def stop(self) -> None:
        self._stop_event.set()

    @property
    def stopping(self) -> bool:
        return self._stop_event.is_set()

    def _load_ocr(self) -> bool:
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
                existing = self._tracks.get(track_id)
                return existing.name if existing else ""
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

    def _update_kinematics(self, player: TrackedPlayer) -> None:
        if player.history.maxlen != self.settings.track_history:
            player.history = deque(player.history, maxlen=self.settings.track_history)
        cx, cy = player.center
        player.history.append((cx, cy, time.perf_counter()))
        if len(player.history) < 2:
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
        player.direction = compute_direction(player.speed, vx, vy)

    def _expire_tracks(self, now: float) -> None:
        expiry = self.settings.track_expiry_seconds
        dead = [tid for tid, p in self._tracks.items() if (now - p.last_seen) > expiry]
        for tid in dead:
            del self._tracks[tid]

    def run(self) -> None:
        camera = None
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
            if camera is None:
                raise RuntimeError("DXcam could not create a capture device. Use borderless/windowed mode on the primary monitor.")
            target_fps = max(5, min(60, self.settings.capture_fps))
            camera.start(target_fps=target_fps, video_mode=True)
            self.status.emit(f"LIVE • capture {target_fps} FPS • detection active")
            self.started_ok.emit()

            prev_time = time.perf_counter()
            while not self._stop_event.is_set():
                t0 = time.perf_counter()
                frame = camera.get_latest_frame()
                t_cap = time.perf_counter()
                if frame is None:
                    self.msleep(4)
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
                t_inf = time.perf_counter()

                now = time.perf_counter()
                fh, fw = frame.shape[:2]
                players: list[TrackedPlayer] = []
                active_ids: set[int] = set()

                if results.boxes is not None:
                    for box in results.boxes:
                        xyxy = box.xyxy[0].cpu().numpy().astype(int).tolist()
                        x1, y1, x2, y2 = xyxy
                        if not _valid_box(x1, y1, x2, y2, fw, fh):
                            continue
                        tid = int(box.id[0]) if box.id is not None else None
                        conf = float(box.conf[0]) if box.conf is not None else 0.0
                        team = self._classify_team(frame, (x1, y1, x2, y2), self.settings.team_color_threshold)
                        name = self._read_name(frame, (x1, y1, x2, y2), tid)

                        if tid is not None and tid in self._tracks:
                            p = self._tracks[tid]
                            p.x1, p.y1, p.x2, p.y2 = x1, y1, x2, y2
                            p.confidence = conf
                            p.team = team
                            if name:
                                p.name = name
                            p.age += 1
                            p.last_seen = now
                        else:
                            p = TrackedPlayer(x1, y1, x2, y2, tid, conf, team, name)
                            p.history = deque(maxlen=self.settings.track_history)
                            p.last_seen = now
                            if tid is not None:
                                self._tracks[tid] = p

                        self._update_kinematics(p)
                        if p.age >= self.settings.min_track_frames or tid is None:
                            players.append(p)
                        if tid is not None:
                            active_ids.add(tid)

                self._expire_tracks(now)

                t_end = time.perf_counter()
                self.metrics.capture_ms = (t_cap - t0) * 1000
                self.metrics.inference_ms = (t_inf - t_cap) * 1000
                self.metrics.postprocess_ms = (t_end - t_inf) * 1000
                self.metrics.total_ms = (t_end - t0) * 1000
                self.metrics.players = len(players)

                fps = 1000.0 / max(1.0, self.metrics.total_ms)
                self.frame_ready.emit(frame.shape, players, fps, f"{self.metrics.total_ms:.0f} ms", self.metrics)
                self._frame_count += 1
                prev_time = now

        except Exception as e:
            self.last_error = str(e)
            self.status.emit(f"ERROR: {e}")
            self.error.emit(str(e))
            log.exception("Vision worker failed")
            traceback.print_exc()
        finally:
            if camera is not None:
                try:
                    camera.stop()
                except Exception:
                    pass
            self.status.emit("Scanner stopped")
