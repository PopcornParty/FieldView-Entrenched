"""Background resource monitoring with no Qt dependency."""
from __future__ import annotations

import subprocess
import threading

import psutil


class ResourceMonitor(threading.Thread):
    """Samples CPU, RAM, and GPU (when available) on a background thread."""

    def __init__(self):
        super().__init__(daemon=True)
        self._stop_event = threading.Event()
        self.cpu = 0.0
        self.ram_percent = 0.0
        self.gpu: float | None = None
        self.gpu_status = "not checked"

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.cpu = psutil.cpu_percent(interval=None)
                self.ram_percent = psutil.virtual_memory().percent
            except Exception:
                pass
            try:
                out = subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                    timeout=1.0,
                    text=True,
                    stderr=subprocess.DEVNULL,
                )
                self.gpu = float(out.strip().split("\n")[0])
                self.gpu_status = "available"
            except Exception:
                self.gpu = None
                self.gpu_status = "unavailable"
            self._stop_event.wait(1.5)
