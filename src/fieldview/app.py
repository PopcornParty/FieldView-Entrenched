"""Main control panel and application entry."""
from __future__ import annotations

import logging
import sys
import threading
from pathlib import Path

import psutil
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .config import AppSettings, list_available_models, load_settings, save_settings
from .overlay import Overlay
from .vision import VisionWorker

log = logging.getLogger("fieldview")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("logs/fieldview.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)

STYLE = """
QMainWindow, QWidget { background:#0b0d12; color:#f1f2f5; font-family:'Segoe UI'; font-size:13px; }
QTabWidget::pane { border:1px solid #252a34; border-radius:10px; }
QTabBar::tab { background:#12151d; color:#8f98a8; padding:11px 18px; margin-right:4px; border-top-left-radius:7px; border-top-right-radius:7px; }
QTabBar::tab:selected { background:#241319; color:#ff6874; border-bottom:2px solid #ef4555; }
QLabel#brand { font-size:26px; font-weight:900; letter-spacing:2px; color:#ff5968; }
QLabel#muted { color:#929aaa; }
QLabel#state { color:#ff6874; font-weight:800; }
QFrame#hero { background:#17121a; border:1px solid #49202a; border-radius:12px; padding:10px; }
QLabel#heroTitle { font-size:18px; font-weight:800; color:#fff; }
QFrame#stat, QFrame#toggleCard { background:#121620; border:1px solid #252c38; border-radius:10px; }
QLabel#statValue { font-size:24px; font-weight:800; color:#ff6874; }
QLabel#cardTitle { font-weight:700; color:#f4f5f7; }
QPushButton { background:#202632; border:1px solid #303847; border-radius:8px; padding:12px; font-weight:700; }
QPushButton:hover { border-color:#ef5362; }
QPushButton#primary { background:#b72f42; border:1px solid #e34c5d; color:white; }
QSlider::groove:horizontal { height:6px; background:#303746; border-radius:3px; }
QSlider::handle:horizontal { background:#f15a69; width:16px; margin:-5px 0; border-radius:8px; }
QGroupBox { border:1px solid #303746; border-radius:9px; margin-top:12px; padding:12px; font-weight:700; }
QGroupBox::title { subcontrol-origin:margin; left:12px; padding:0 5px; color:#ff6874; }
QPlainTextEdit { background:#080a0f; border:1px solid #252c38; border-radius:8px; color:#b8c0ce; }
QCheckBox::indicator { width:18px; height:18px; }
QCheckBox::indicator:unchecked { background:#242b37; border:1px solid #505b6d; border-radius:5px; }
QCheckBox::indicator:checked { background:#e34c5d; border:1px solid #ff7c87; border-radius:5px; }
QComboBox { background:#202632; border:1px solid #303847; border-radius:6px; padding:6px; }
"""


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
        self._resource_timer = QTimer(self)
        self._resource_timer.timeout.connect(self._poll_resources)
        self._resource_timer.start(1500)

        self.setWindowTitle("FIELDVIEW // Entrenched")
        self.resize(*self.settings.last_window_geometry[2:])
        self.move(*self.settings.last_window_geometry[:2])
        self.setStyleSheet(STYLE)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("FIELDVIEW")
        title.setObjectName("brand")
        sub = QLabel("ENTRENCHED  /  LIVE VISUAL OVERLAY")
        sub.setObjectName("muted")
        header.addWidget(title)
        header.addWidget(sub)
        header.addStretch()
        self.state = QLabel("● OFFLINE")
        self.state.setObjectName("state")
        header.addWidget(self.state)
        layout.addLayout(header)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self._build_overview()
        self._build_visuals()
        self._build_tuning()
        self._build_models()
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
        self.fps_stat = self._stat("—", "VISION FPS")
        self.delay_stat = self._stat("—", "PROCESS TIME")
        self.cpu_stat = self._stat("—", "CPU %")
        stats.addWidget(self.player_stat)
        stats.addWidget(self.fps_stat)
        stats.addWidget(self.delay_stat)
        stats.addWidget(self.cpu_stat)
        layout.addLayout(stats)

        controls = QHBoxLayout()
        self.start_btn = QPushButton("▶  START LIVE SCAN")
        self.start_btn.setObjectName("primary")
        self.start_btn.clicked.connect(self.toggle_scan)
        self.overlay_btn = QPushButton("SHOW OVERLAY")
        self.overlay_btn.clicked.connect(self.toggle_overlay)
        controls.addWidget(self.start_btn, 2)
        controls.addWidget(self.overlay_btn, 1)
        layout.addLayout(controls)

        note = QLabel("External screen analysis only • no injection • no memory reading • no automated input")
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
            card.check.stateChanged.connect(self._apply_overlay_settings)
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
            "Place custom .pt files in the models/ folder. "
            "See TRAINING.md for the annotation and training pipeline. "
            "Switching models requires stopping and restarting the scanner."
        )
        note.setWordWrap(True)
        note.setObjectName("muted")
        layout.addWidget(note)
        layout.addStretch()
        self.tabs.addTab(page, "MODELS")

    def _build_log(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)
        self.tabs.addTab(page, "LOG")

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

    def _on_model_change(self, text: str):
        self.settings.model_path = text

    def _poll_resources(self):
        cpu = psutil.cpu_percent(interval=None)
        self.cpu_stat.value.setText(f"{cpu:.0f}")
        # GPU usage is best-effort; nvidia-smi may not be available
        gpu = 0.0
        try:
            import subprocess
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                timeout=1.5,
                text=True,
            )
            gpu = float(out.strip().split("\n")[0])
        except Exception:
            pass
        if self.overlay.isVisible():
            self.overlay.cpu = cpu
            self.overlay.gpu = gpu
            self.overlay.update()

    def toggle_scan(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait(4000)
            self.worker = None
            self.overlay.hide()
            self.start_btn.setText("▶  START LIVE SCAN")
            self.state.setText("● OFFLINE")
            self.log.appendPlainText("Scanner stopped.")
            return

        self.worker = VisionWorker(self.settings.detection, self.settings.model_path)
        self.worker.frame_ready.connect(self.on_frame)
        self.worker.status.connect(self.on_status)
        self.worker.start()
        self.start_btn.setText("■  STOP LIVE SCAN")
        self.state.setText("● STARTING")
        self.log.appendPlainText(f"Starting scanner with model: {self.settings.model_path}")

    def on_frame(self, shape, players, fps, latency):
        self.overlay.update_data(shape, players, fps, latency, self.overlay.cpu, self.overlay.gpu)
        self.player_stat.value.setText(str(len(players)))
        self.fps_stat.value.setText(f"{fps:.0f}")
        self.delay_stat.value.setText(latency)
        self.state.setText("● LIVE")

    def on_status(self, msg: str):
        self.status_label.setText(msg)
        self.log.appendPlainText(msg)
        if msg.startswith("ERROR:"):
            self.state.setText("● ERROR")
            self.start_btn.setText("▶  START LIVE SCAN")

    def toggle_overlay(self):
        visible = not self.overlay.isVisible()
        self.overlay.setVisible(visible)
        self.overlay_btn.setText("HIDE OVERLAY" if visible else "SHOW OVERLAY")

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait(4000)
        geo = self.geometry()
        self.settings.last_window_geometry = [geo.x(), geo.y(), geo.width(), geo.height()]
        save_settings(self.settings)
        self.overlay.close()
        event.accept()


def main():
    Path("logs").mkdir(exist_ok=True)
    Path("config").mkdir(exist_ok=True)
    Path("models").mkdir(exist_ok=True)
    app = QApplication(sys.argv)
    app.setApplicationName("FIELDVIEW")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
