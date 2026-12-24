"""FIELDVIEW configuration and persistence."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

CONFIG_PATH = Path("config/settings.json")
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


@dataclass
class AppSettings:
    model_path: str = DEFAULT_MODEL
    capture_fps: int = 30
    always_on_top: bool = True
    overlay: OverlaySettings = field(default_factory=OverlaySettings)
    detection: DetectionSettings = field(default_factory=DetectionSettings)
    last_window_geometry: list[int] = field(default_factory=lambda: [100, 100, 820, 700])


def load_settings() -> AppSettings:
    if not CONFIG_PATH.exists():
        return AppSettings()
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        overlay = OverlaySettings(**data.pop("overlay", {}))
        detection = DetectionSettings(**data.pop("detection", {}))
        return AppSettings(overlay=overlay, detection=detection, **data)
    except Exception:
        return AppSettings()


def save_settings(settings: AppSettings) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(settings)
    CONFIG_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def list_available_models() -> list[Path]:
    models = [Path(DEFAULT_MODEL)]
    if CUSTOM_MODEL_DIR.exists():
        models.extend(CUSTOM_MODEL_DIR.glob("*.pt"))
    return models
