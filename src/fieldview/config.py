"""FIELDVIEW configuration and persistence with validation and recovery."""
from __future__ import annotations

import json
import logging
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

log = logging.getLogger("fieldview.config")

CONFIG_PATH = Path("config/settings.json")
CONFIG_BACKUP = Path("config/settings.json.bak")
DEFAULT_MODEL = "yolov8n.pt"
CUSTOM_MODEL_DIR = Path("models")


@dataclass
class OverlaySettings:
    show_boxes: bool = True
    show_names: bool = True
    show_radar: bool = True
    show_trails: bool = True
    show_crosshair: bool = False
    show_confidence: bool = True
    show_velocity: bool = True
    box_thickness: int = 2
    label_opacity: int = 220
    radar_size: int = 160
    radar_x: int = -120
    radar_y: int = 120
    friend_color: str = "#32E68C"
    opponent_color: str = "#FF4B55"
    unknown_color: str = "#FFB941"
    uncertain_color: str = "#46A5FF"
    crosshair_color: str = "#FF505A"

    def validate(self) -> None:
        self.box_thickness = max(1, min(8, int(self.box_thickness)))
        self.label_opacity = max(50, min(255, int(self.label_opacity)))
        self.radar_size = max(80, min(400, int(self.radar_size)))


@dataclass
class DetectionSettings:
    confidence: float = 0.30
    iou: float = 0.45
    imgsz: int = 640
    max_det: int = 50
    ocr_enabled: bool = True
    ocr_interval: float = 1.2
    team_color_threshold: float = 0.04
    track_history: int = 24
    min_track_frames: int = 2
    capture_fps: int = 30

    def validate(self) -> None:
        self.confidence = max(0.05, min(0.95, float(self.confidence)))
        self.iou = max(0.1, min(0.9, float(self.iou)))
        self.imgsz = max(320, min(1280, int(self.imgsz)))
        self.max_det = max(1, min(200, int(self.max_det)))
        self.ocr_interval = max(0.2, min(10.0, float(self.ocr_interval)))
        self.team_color_threshold = max(0.01, min(0.3, float(self.team_color_threshold)))
        self.track_history = max(4, min(120, int(self.track_history)))
        self.min_track_frames = max(1, min(30, int(self.min_track_frames)))
        self.capture_fps = max(5, min(60, int(self.capture_fps)))


@dataclass
class AppSettings:
    model_path: str = DEFAULT_MODEL
    always_on_top: bool = True
    overlay: OverlaySettings = field(default_factory=OverlaySettings)
    detection: DetectionSettings = field(default_factory=DetectionSettings)
    last_window_geometry: list[int] = field(default_factory=lambda: [100, 100, 900, 720])

    def validate(self) -> None:
        self.overlay.validate()
        self.detection.validate()
        if not isinstance(self.last_window_geometry, list) or len(self.last_window_geometry) != 4:
            self.last_window_geometry = [100, 100, 900, 720]
        self.last_window_geometry = [max(0, int(x)) for x in self.last_window_geometry[:4]]


def load_settings() -> AppSettings:
    """Load settings with validation and automatic recovery from corruption."""
    if not CONFIG_PATH.exists():
        log.info("No settings file found, using defaults")
        return AppSettings()

    try:
        raw = CONFIG_PATH.read_text(encoding="utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("Settings root is not an object")

        overlay_data = data.pop("overlay", {}) or {}
        detection_data = data.pop("detection", {}) or {}

        overlay = OverlaySettings(**{k: v for k, v in overlay_data.items() if k in OverlaySettings.__dataclass_fields__})
        detection = DetectionSettings(**{k: v for k, v in detection_data.items() if k in DetectionSettings.__dataclass_fields__})

        known = {k: v for k, v in data.items() if k in AppSettings.__dataclass_fields__}
        settings = AppSettings(overlay=overlay, detection=detection, **known)
        settings.validate()
        log.info("Settings loaded and validated")
        return settings

    except Exception as e:
        log.warning("Settings load failed (%s). Attempting recovery.", e)
        try:
            if CONFIG_PATH.exists():
                shutil.copy2(CONFIG_PATH, CONFIG_BACKUP)
                log.info("Corrupt settings backed up to %s", CONFIG_BACKUP)
        except Exception:
            pass
        return AppSettings()


def save_settings(settings: AppSettings) -> bool:
    """Save settings. Returns True on success."""
    try:
        settings.validate()
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(settings)
        tmp = CONFIG_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(CONFIG_PATH)
        log.debug("Settings saved")
        return True
    except Exception as e:
        log.error("Failed to save settings: %s", e)
        return False


def list_available_models() -> list[Path]:
    models = [Path(DEFAULT_MODEL)]
    if CUSTOM_MODEL_DIR.exists():
        models.extend(sorted(CUSTOM_MODEL_DIR.glob("*.pt")))
    return models
