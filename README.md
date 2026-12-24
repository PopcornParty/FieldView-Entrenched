# FIELDVIEW — Entrenched Live Visual Overlay

External Windows desktop application that analyses the visible screen and draws a separate always-on-top overlay. It does not modify Roblox, inject code, read game memory, or automate any input.

## Features

- Continuous desktop capture (DXcam, configurable FPS).
- YOLO person detection with ByteTrack persistent IDs.
- Per-track velocity, speed, and compass direction.
- Conservative colour-based team cues (FRIEND / OPPONENT / UNCERTAIN / UNKNOWN).
- Optional RapidOCR name-tag reading.
- Transparent overlay with boxes, labels, trails, screen-relative radar, optional crosshair.
- Auto-saving validated settings with corruption recovery.
- Diagnostics tab: uptime, CPU/RAM, frame timings, JSON export.
- Custom training pipeline.

## Installation (Windows 10/11)

1. Install **Python 3.11 x64** from python.org and tick “Add Python to PATH”.
2. Clone or download this repository.
3. Double-click `START_HERE.bat`.

The launcher creates a `.venv`, installs dependencies, and starts the application. First model load downloads YOLOv8n weights.

## Usage

1. Open Entrenched in windowed or borderless mode on the primary monitor.
2. Click **START LIVE SCAN**, then **SHOW OVERLAY**.
3. Adjust confidence, capture FPS, and visual options.
4. Use the DIAGNOSTICS tab to monitor performance and export reports.
5. Place custom `.pt` models in `models/` and select them on the MODELS tab.

## Building a standalone executable (optional)

On a Windows machine with the dependencies installed:

```bat
pip install pyinstaller
pyinstaller fieldview.spec
```

The result appears in `dist/FieldView/`. This build has not been executed in the repository; test it yourself.

## Training

See `TRAINING.md`.

## Testing

```bat
pip install pytest
PYTHONPATH=src pytest tests/ -v
```

Hardware-dependent paths are not fully covered by the unit tests.

## Limitations

- Default model is a general COCO person detector. Roblox avatars often require a custom trained model.
- Radar is screen-relative only.
- Team labels are tentative colour cues.
- DXcam works best with the game visible on the primary monitor in borderless/windowed mode.
- Full end-to-end testing requires a real Windows environment.

## Boundaries

External visual analysis only. No injection, memory reading, anti-cheat bypasses, or automated input.
