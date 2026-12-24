"""Main control panel with cooperative shutdown, background monitoring, and diagnostics."""
from __future__ import annotations

import json
import logging
import platform
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .config import app_root, list_available_models, load_settings, save_settings
from .overlay import Overlay
from .vision import FrameMetrics, VisionWorker

log = logging.getLogger("fieldview")


def _setup_logging() -> None:
    root = app_root()
    (root / "logs").mkdir(parents=True, exist_ok=True)
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "models").mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(root / "logs" / "fieldview.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


STYLE = """
QMainWindow, QWidget { background:#0b0d12; color:#f1f2f5; font-family:'Segoe UI'; font-size:13px; }
QTabWidget::pane { border:1px solid #252a34; border-radius:10px; }
QTabBar::tab { background:#12151d; color:#8f98a8; padding:10px 16px; margin-right:3px; border-top-left-radius:7px; border-top-right-radius:7px; }
QTabBar::tab:selected { background:#241319; color:#ff6874; border-bottom:2px solid #ef4555; }
QLabel#brand { font-size:26px; font-weight:900; letter-spacing:2px; color:#ff5968; }
QLabel#muted { color:#929aaa; }
QLabel#state { color:#ff6874; font-weight:800; }
QFrame#hero { background:#17121a; border:1px solid #49202a; border-radius:12px; padding:10px; }
QLabel#heroTitle { font-size:18px; font-weight:800; color:#fff; }
QFrame#stat, QFrame#toggleCard { background:#121620; border:1px solid #252c38; border-radius:10px; }
QLabel#statValue { font-size:22px; font-weight:800; color:#ff6874; }
QLabel#cardTitle { font-weight:700; color:#f4f5f7; }
QPushButton { background:#202632; border:1px solid #303847; border-radius:8px; padding:11px; font-weight:700; }
QPushButton:hover { border-color:#ef5362; }
QPushButton#primary { background:#b72f42; border:1px solid #e34c5d; color:white; }
QSlider::groove:horizontal { height:6px; background:#303746; border-radius:3px; }
QSlider::handle:horizontal { background:#f15a69; width:16px; margin:-5px 0; border-radius:8px; }
QGroupBox { border:1px solid #303746; border-radius:9px; margin-top:12px; padding:12px; font-weight:700; }
QGroupBox::title { subcontrol-origin:margin; left:12px; padding:0 5px; color:#ff6874; }
QPlainTextEdit { background:#080a0f; border:1px solid #252c38; border-radius:8px; color:#b8c0ce; font-family:Consolas,monospace; }
QCheckBox::indicator { width:18px; height:18px; }
QCheckBox::indicator:unchecked { background:#242b37; border:1px solid #505b6d; border-radius:5px; }
QCheckBox::indicator:checked { background:#e34c5d; border:1px solid #ff7c87; border-radius:5px; }
QComboBox { background:#202632; border:1px solid #303847; border-radius:6px; padding:6px; }
"""


class ResourceMonitor(threading.Thread):
    """Background resource sampler so the UI thread never blocks on nvidia-smi."""

    def __init__(self):
        super().__init__(daemon=True)
        self._stop = threading.Event()
        self.cpu = 0.0
        self.ram_percent = 0.0
        self.gpu = None
        self.gpu_status = "not checked"

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        while not self._stop.is_set():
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
            self._stop.wait(1.5)


class ToggleCard(QFrame):
    def __init__(self, title: str, subtitle: str, checked: bool = True):
        super().__init__()
        self.setObjectName("toggleCard")
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 8, 12, 8)
        col = QVBoxLayout()
        t = QLabel(title)
        t.setObjectName("cardTitle")
        s = QLabel(subtitle)
        s.setObjectName("muted")
        col.addWidget(t)
        col.addWidget(s)
        row.addLayout(col, 1)
        self.check = QCheckBox()
        self.check.setChecked(checked)
        row.addWidget(self.check)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = load_settings()
        self.worker: VisionWorker | None = None
        self.overlay = Overlay(self.settings.overlay)
        self._start_time = time.time()
        self._last_metrics: FrameMetrics | None = None
        self._last_capture_time: float | None = None
        self._error_count = 0
        self._error_history: list[str] = []
        self._model_status = "not loaded"

        self.monitor = ResourceMonitor()
        self.monitor.start()

        self._ui_timer = QTimer(self)
        self._ui_timer.timeout.connect(self._refresh_ui_stats)
        self._ui_timer.start(800)

        self.setWindowTitle("FIELDVIEW // Entrenched")
        geo = self.settings.last_window_geometry
        self.resize(geo[2], geo[3])
        self.move(geo[0], geo[1])
        self.setStyleSheet(STYLE)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("FIELDVIEW")
        title.setObjectName("brand")
        sub = QLabel("ENTRENCHED  /  LIVE VISUAL OVERLAY")
        sub.setObjectName("muted")
        header.addWidget(title)
        header.addWidget(sub)
        header.addStretch()
        self.state = QLabel("\u25cf OFFLINE")
        self.state.setObjectName("state")
        header.addWidget(self.state)
        layout.addLayout(header)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self._build_overview()
        self._build_visuals()
        self._build_tuning()
        self._build_models()
        self._build_diagnostics()
        self._build_about()
        self._build_log()

        self.log.appendPlainText("FIELDVIEW initialized. Ready.")
        self._apply_overlay_settings()

    def _stat(self, value: str, label: str) -> QFrame:
        f = QFrame()
        f.setObjectName("stat")
        l = QVBoxLayout(f)
        v = QLabel(value)
        v.setObjectName("statValue")
        t = QLabel(label)
        t.setObjectName("muted")
        l.addWidget(v)
        l.addWidget(t)
        f.value = v
        return f

    def _build_overview(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        hero = QFrame()
        hero.setObjectName("hero")
        hv = QVBoxLayout(hero)
        h = QLabel("LIVE FIELD INTELLIGENCE")
        h.setObjectName("heroTitle")
        self.status_label = QLabel("Start the live scanner when Entrenched is open in windowed/borderless mode.")
        self.status_label.setWordWrap(True)
        self.status_label.setObjectName("muted")
        hv.addWidget(h)
        hv.addWidget(self.status_label)
        layout.addWidget(hero)

        stats = QHBoxLayout()
        self.player_stat = self._stat("0", "TRACKED")
        self.fps_stat = self._stat("\u2014", "VISION FPS")
        self.delay_stat = self._stat("\u2014", "PROCESS TIME")
        self.cpu_stat = self._stat("\u2014", "CPU %")
        stats.addWidget(self.player_stat)
        stats.addWidget(self.fps_stat)
        stats.addWidget(self.delay_stat)
        stats.addWidget(self.cpu_stat)
        layout.addLayout(stats)

        controls = QHBoxLayout()
        self.start_btn = QPushButton("\u25b6  START LIVE SCAN")
        self.start_btn.setObjectName("primary")
        self.start_btn.clicked.connect(self.toggle_scan)
        self.overlay_btn = QPushButton("SHOW OVERLAY")
        self.overlay_btn.clicked.connect(self.toggle_overlay)
        controls.addWidget(self.start_btn, 2)
        controls.addWidget(self.overlay_btn, 1)
        layout.addLayout(controls)

        note = QLabel("External screen analysis only \u2022 no injection \u2022 no memory reading \u2022 no automated input")
        note.setObjectName("muted")
        layout.addWidget(note)
        layout.addStretch()
        self.tabs.addTab(page, "OVERVIEW")

    def _build_visuals(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.boxes = ToggleCard("Player boxes", "Outline detected characters", self.settings.overlay.show_boxes)
        self.names = ToggleCard("Name labels", "OCR text when readable", self.settings.overlay.show_names)
        self.radar = ToggleCard("Screen radar", "Relative screen positions", self.settings.overlay.show_radar)
        self.trails = ToggleCard("Tracking trails", "Recent movement history", self.settings.overlay.show_trails)
        self.cross = ToggleCard("Centre marker", "Optional crosshair", self.settings.overlay.show_crosshair)
        self.conf_lbl = ToggleCard("Confidence", "Show detection confidence", self.settings.overlay.show_confidence)
        self.vel_lbl = ToggleCard("Velocity", "Show direction and speed", self.settings.overlay.show_velocity)
        for card in (self.boxes, self.names, self.radar, self.trails, self.cross, self.conf_lbl, self.vel_lbl):
            layout.addWidget(card)
            card.check.stateChanged.connect(self._on_visual_change)
        layout.addStretch()
        self.tabs.addTab(page, "VISUALS")

    def _build_tuning(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        group = QGroupBox("Detection")
        gl = QVBoxLayout(group)
        self.conf_label = QLabel(f"Confidence: {self.settings.detection.confidence:.2f}")
        gl.addWidget(self.conf_label)
        self.conf_slider = QSlider(Qt.Orientation.Horizontal)
        self.conf_slider.setRange(10, 80)
        self.conf_slider.setValue(int(self.settings.detection.confidence * 100))
        self.conf_slider.valueChanged.connect(self._set_conf)
        gl.addWidget(self.conf_slider)

        self.fps_label = QLabel(f"Capture FPS: {self.settings.detection.capture_fps}")
        gl.addWidget(self.fps_label)
        self.fps_slider = QSlider(Qt.Orientation.Horizontal)
        self.fps_slider.setRange(5, 60)
        self.fps_slider.setValue(self.settings.detection.capture_fps)
        self.fps_slider.valueChanged.connect(self._set_fps)
        gl.addWidget(self.fps_slider)
        layout.addWidget(group)

        info = QLabel(
            "Team classification uses only visible tag-colour cues. "
            "If colours are ambiguous the label remains UNKNOWN. "
            "A readable name does not determine team affiliation.\n\n"
            "The bundled YOLO model is a general COCO person detector. "
            "Roblox avatars often require a custom model trained on labelled Entrenched screenshots."
        )
        info.setWordWrap(True)
        info.setObjectName("muted")
        layout.addWidget(info)
        layout.addStretch()
        self.tabs.addTab(page, "TUNING")

    def _build_models(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Active detection model"))
        self.model_combo = QComboBox()
        for p in list_available_models():
            self.model_combo.addItem(str(p), str(p))
        idx = self.model_combo.findText(self.settings.model_path)
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)
        self.model_combo.currentTextChanged.connect(self._on_model_change)
        layout.addWidget(self.model_combo)
        note = QLabel(
            "Place custom .pt files in the models/ folder next to the application. "
            "See TRAINING.md for the annotation and training pipeline. "
            "Switching models requires stopping and restarting the scanner."
        )
        note.setWordWrap(True)
        note.setObjectName("muted")
        layout.addWidget(note)
        layout.addStretch()
        self.tabs.addTab(page, "MODELS")

    def _build_diagnostics(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.diag_text = QPlainTextEdit()
        self.diag_text.setReadOnly(True)
        layout.addWidget(self.diag_text)
        btn_row = QHBoxLayout()
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self._refresh_diagnostics)
        export = QPushButton("Export Report")
        export.clicked.connect(self._export_diagnostics)
        btn_row.addWidget(refresh)
        btn_row.addWidget(export)
        btn_row.addStretch()
        layout.addLayout(btn_row)
        self.tabs.addTab(page, "DIAGNOSTICS")
        self._refresh_diagnostics()

    def _build_about(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        about = QLabel(
            "<b>FIELDVIEW</b> v1.2<br>"
            "External live visual-analysis overlay for Roblox Entrenched.<br><br>"
            "This application analyses the visible screen only. "
            "It does not inject code, read game memory, or automate any input.<br><br>"
            "Dependencies: PySide6, OpenCV, Ultralytics YOLO, DXcam, RapidOCR, psutil.<br>"
            "Default detector: YOLOv8n (COCO person). Custom models supported.<br><br>"
            "See README.md and TRAINING.md for full details."
        )
        about.setWordWrap(True)
        layout.addWidget(about)
        layout.addStretch()
        self.tabs.addTab(page, "ABOUT")

    def _build_log(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)
        self.tabs.addTab(page, "LOG")

    def _on_visual_change(self):
        self._apply_overlay_settings()
        save_settings(self.settings)

    def _apply_overlay_settings(self):
        o = self.settings.overlay
        o.show_boxes = self.boxes.check.isChecked()
        o.show_names = self.names.check.isChecked()
        o.show_radar = self.radar.check.isChecked()
        o.show_trails = self.trails.check.isChecked()
        o.show_crosshair = self.cross.check.isChecked()
        o.show_confidence = self.conf_lbl.check.isChecked()
        o.show_velocity = self.vel_lbl.check.isChecked()
        self.overlay.update()

    def _set_conf(self, value: int):
        conf = value / 100.0
        self.settings.detection.confidence = conf
        self.conf_label.setText(f"Confidence: {conf:.2f}")
        if self.worker:
            self.worker.settings.confidence = conf
        save_settings(self.settings)

    def _set_fps(self, value: int):
        self.settings.detection.capture_fps = value
        self.fps_label.setText(f"Capture FPS: {value}")
        save_settings(self.settings)

    def _on_model_change(self, text: str):
        self.settings.model_path = text
        save_settings(self.settings)

    def _refresh_ui_stats(self):
        self.cpu_stat.value.setText(f"{self.monitor.cpu:.0f}")
        if self.overlay.isVisible():
            self.overlay.cpu = self.monitor.cpu
            self.overlay.gpu = self.monitor.gpu or 0.0
            self.overlay.update()

    def _refresh_diagnostics(self):
        uptime = int(time.time() - self._start_time)
        mem = psutil.virtual_memory()
        last_cap = "never" if self._last_capture_time is None else f"{time.time() - self._last_capture_time:.1f}s ago"
        gpu_line = f"GPU: {self.monitor.gpu:.0f}%" if self.monitor.gpu is not None else f"GPU: {self.monitor.gpu_status}"
        lines = [
            f"Uptime: {uptime}s",
            f"Python: {platform.python_version()}  Platform: {platform.platform()}",
            f"CPU: {self.monitor.cpu:.0f}%  RAM: {mem.percent:.0f}% ({mem.used // 1024 // 1024} MB)",
            gpu_line,
            f"Model: {self.settings.model_path}",
            f"Model status: {self._model_status}",
            f"Capture FPS setting: {self.settings.detection.capture_fps}",
            f"Last successful frame: {last_cap}",
            f"Errors this session: {self._error_count}",
        ]
        if self._last_metrics:
            m = self._last_metrics
            lines.append(
                f"Last frame: capture {m.capture_ms:.1f}ms  inference {m.inference_ms:.1f}ms  "
                f"post {m.postprocess_ms:.1f}ms  total {m.total_ms:.1f}ms  players {m.players}"
            )
        if self.worker and self.worker.isRunning():
            lines.append("Scanner: RUNNING")
        else:
            lines.append("Scanner: STOPPED")
        if self._error_history:
            lines.append("Recent errors:")
            lines.extend(f"  - {e}" for e in self._error_history[-5:])
        self.diag_text.setPlainText("\n".join(lines))

    def _export_diagnostics(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Diagnostics", "fieldview_diag.json", "JSON (*.json)")
        if not path:
            return
        data = {
            "uptime_s": int(time.time() - self._start_time),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "model": self.settings.model_path,
            "model_status": self._model_status,
            "cpu_percent": self.monitor.cpu,
            "gpu_percent": self.monitor.gpu,
            "gpu_status": self.monitor.gpu_status,
            "errors": self._error_count,
            "error_history": self._error_history[-10:],
            "settings": {
                "confidence": self.settings.detection.confidence,
                "capture_fps": self.settings.detection.capture_fps,
            },
        }
        if self._last_metrics:
            data["last_frame"] = {
                "capture_ms": self._last_metrics.capture_ms,
                "inference_ms": self._last_metrics.inference_ms,
                "postprocess_ms": self._last_metrics.postprocess_ms,
                "total_ms": self._last_metrics.total_ms,
                "players": self._last_metrics.players,
            }
        try:
            Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
            self.log.appendPlainText(f"Diagnostics exported to {path}")
        except Exception as e:
            QMessageBox.warning(self, "Export failed", str(e))

    def toggle_scan(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            finished = self.worker.wait(6000)
            if not finished:
                log.warning("Worker did not stop within timeout; leaving it to finish cooperatively")
            self.worker = None
            self.overlay.hide()
            self.start_btn.setText("\u25b6  START LIVE SCAN")
            self.state.setText("\u25cf OFFLINE")
            self._model_status = "stopped"
            self.log.appendPlainText("Scanner stopped.")
            return

        if self.worker is not None and self.worker.isRunning():
            QMessageBox.warning(self, "Busy", "A previous worker is still shutting down.")
            return

        model_path = self.settings.model_path
        if model_path != "yolov8n.pt" and not Path(model_path).exists():
            QMessageBox.critical(self, "Model missing", f"Model file not found:\n{model_path}")
            return

        self.worker = VisionWorker(self.settings.detection, model_path)
        self.worker.frame_ready.connect(self.on_frame)
        self.worker.status.connect(self.on_status)
        self.worker.error.connect(self.on_error)
        self.worker.finished.connect(self.on_worker_finished)
        self.worker.start()
        self.start_btn.setText("\u25a0  STOP LIVE SCAN")
        self.state.setText("\u25cf STARTING")
        self._model_status = "loading"
        self.log.appendPlainText(f"Starting scanner with model: {model_path}")

    def on_frame(self, shape, players, fps, latency, metrics):
        self._last_metrics = metrics
        self._last_capture_time = time.time()
        self._model_status = "loaded"
        self.overlay.update_data(shape, players, fps, latency, self.monitor.cpu, self.monitor.gpu or 0.0)
        self.player_stat.value.setText(str(len(players)))
        self.fps_stat.value.setText(f"{fps:.0f}")
        self.delay_stat.value.setText(latency)
        self.state.setText("\u25cf LIVE")

    def on_status(self, msg: str):
        self.status_label.setText(msg)
        self.log.appendPlainText(msg)

    def on_error(self, msg: str):
        self._error_count += 1
        self._error_history.append(msg[:200])
        self.state.setText("\u25cf ERROR")
        self.start_btn.setText("\u25b6  START LIVE SCAN")
        self._model_status = "error"
        QMessageBox.critical(self, "Scanner Error", msg)

    def on_worker_finished(self):
        if self.state.text() != "\u25cf ERROR":
            self.state.setText("\u25cf OFFLINE")
            self.start_btn.setText("\u25b6  START LIVE SCAN")
        self.worker = None

    def toggle_overlay(self):
        visible = not self.overlay.isVisible()
        self.overlay.setVisible(visible)
        self.overlay_btn.setText("HIDE OVERLAY" if visible else "SHOW OVERLAY")

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait(4000)
        self.monitor.stop()
        geo = self.geometry()
        self.settings.last_window_geometry = [geo.x(), geo.y(), geo.width(), geo.height()]
        save_settings(self.settings)
        self.overlay.close()
        event.accept()


def main():
    _setup_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("FIELDVIEW")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
