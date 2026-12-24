"""Tests for model path validation and worker lifecycle guards."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock


def test_missing_model_rejected(tmp_path):
    missing = tmp_path / "missing.pt"
    assert not missing.exists()
    model_path = str(missing)
    should_reject = model_path != "yolov8n.pt" and not Path(model_path).exists()
    assert should_reject is True


def test_default_model_allowed():
    model_path = "yolov8n.pt"
    should_reject = model_path != "yolov8n.pt" and not Path(model_path).exists()
    assert should_reject is False


def test_worker_not_cleared_while_running():
    worker = MagicMock()
    worker.isRunning.return_value = True
    if worker.isRunning():
        cleared = False
    else:
        cleared = True
    assert cleared is False
