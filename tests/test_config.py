"""Tests for configuration loading, validation, and recovery."""
from __future__ import annotations

import json

from fieldview.config import AppSettings, DetectionSettings, OverlaySettings, load_settings, save_settings


def test_defaults():
    s = AppSettings()
    assert s.detection.confidence == 0.30
    assert s.overlay.show_boxes is True
    s.validate()


def test_validation_clamps():
    d = DetectionSettings(confidence=1.5, capture_fps=200, track_history=1, track_expiry_seconds=0.01)
    d.validate()
    assert d.confidence == 0.95
    assert d.capture_fps == 60
    assert d.track_history == 4
    assert d.track_expiry_seconds == 0.3


def test_save_and_load(tmp_path, monkeypatch):
    monkeypatch.setattr("fieldview.config.app_root", lambda: tmp_path)
    (tmp_path / "config").mkdir(exist_ok=True)
    s = AppSettings()
    s.detection.confidence = 0.55
    assert save_settings(s) is True
    loaded = load_settings()
    assert loaded.detection.confidence == 0.55


def test_corrupt_recovery(tmp_path, monkeypatch):
    monkeypatch.setattr("fieldview.config.app_root", lambda: tmp_path)
    cfg = tmp_path / "config" / "settings.json"
    cfg.parent.mkdir(exist_ok=True)
    cfg.write_text("{ this is not json", encoding="utf-8")
    loaded = load_settings()
    assert isinstance(loaded, AppSettings)
    assert loaded.detection.confidence == 0.30
    assert cfg.with_suffix(".json.bak").exists()


def test_unknown_keys_ignored(tmp_path, monkeypatch):
    monkeypatch.setattr("fieldview.config.app_root", lambda: tmp_path)
    cfg = tmp_path / "config" / "settings.json"
    cfg.parent.mkdir(exist_ok=True)
    data = {"detection": {"confidence": 0.4, "unknown_field": 999}, "overlay": {"show_boxes": False}}
    cfg.write_text(json.dumps(data), encoding="utf-8")
    loaded = load_settings()
    assert loaded.detection.confidence == 0.4
    assert loaded.overlay.show_boxes is False


def test_overlay_validation():
    o = OverlaySettings(box_thickness=99, label_opacity=1, radar_size=10)
    o.validate()
    assert o.box_thickness == 8
    assert o.label_opacity == 50
    assert o.radar_size == 80
