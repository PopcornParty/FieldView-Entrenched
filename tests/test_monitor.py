"""Tests for ResourceMonitor lifecycle and worker shutdown behaviour."""
from __future__ import annotations

import time
from unittest.mock import patch

from fieldview.monitor import ResourceMonitor


def test_resource_monitor_start_stop():
    mon = ResourceMonitor()
    mon.start()
    assert mon.is_alive()
    time.sleep(0.2)
    mon.stop()
    mon.join(timeout=2.0)
    assert not mon.is_alive()


def test_resource_monitor_gpu_unavailable():
    mon = ResourceMonitor()
    with patch("subprocess.check_output", side_effect=FileNotFoundError):
        mon.start()
        time.sleep(0.3)
        mon.stop()
        mon.join(timeout=2.0)
    assert mon.gpu is None
    assert mon.gpu_status == "unavailable"


def test_resource_monitor_stop_is_idempotent():
    mon = ResourceMonitor()
    mon.stop()
    mon.stop()
    assert mon._stop_event.is_set()
