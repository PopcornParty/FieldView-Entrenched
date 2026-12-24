# FIELDVIEW — Entrenched Live Visual Overlay

External Windows desktop application that analyses the visible screen and draws a separate always-on-top overlay. It does not modify Roblox, inject code, read game memory, or automate any input.

## Features

- Continuous desktop capture (DXcam, ~30 FPS target).
- YOLO person detection with ByteTrack persistent IDs.
- Per-track velocity, speed, and compass direction.
- Conservative colour-based team cues (FRIEND / OPPONENT / UNCERTAIN / UNKNOWN). Ambiguous cases stay UNKNOWN.
- Optional RapidOCR name-tag reading with rate limiting.
- Transparent overlay: boxes, labels, trails, screen-relative radar with direction ticks, optional crosshair.
- Configurable confidence, model selection, visual toggles.
- Settings persistence (`config/settings.json`).
- Live FPS, processing latency, CPU and best-effort GPU usage.
- Custom training pipeline (`python -m fieldview.train`).
- Logging to `logs/fieldview.log`.

## Installation (Windows 10/11)

1. Install **Python 3.11 x64** from python.org and tick “Add Python to PATH”.
2. Extract this folder to a writable location.
3. Double-click `START_HERE.bat`.

The script creates a local `.venv`, installs dependencies, and launches the application. The first model load downloads YOLOv8n weights.

## Usage

1. Launch Entrenched in windowed or borderless mode on the primary monitor.
2. In FIELDVIEW click **START LIVE SCAN**, then **SHOW OVERLAY**.
3. Adjust confidence and visual options on the TUNING and VISUALS tabs.
4. Switch models on the MODELS tab (place custom `.pt` files in `models/`).

Hotkeys are not currently bound; use the control panel.

## Training a custom detector

See `TRAINING.md`.

## Project layout

```
START_HERE.bat
requirements.txt
README.md
TRAINING.md
CHANGELOG.md
config/settings.json          (created at runtime)
logs/fieldview.log
models/                       (custom checkpoints)
datasets/                     (your labelled data)
src/fieldview/
  __init__.py
  app.py                      (main window)
  config.py                   (settings)
  vision.py                   (capture + detection + tracking)
  overlay.py                  (transparent renderer)
  train.py                    (training entry point)
```

## Limitations

- The default model is a general COCO person detector. Roblox blocky avatars are frequently missed or confused with scenery until a custom model is trained on labelled Entrenched screenshots.
- Radar is screen-relative only. Off-screen players are not shown.
- Team labels are tentative colour cues only. Insufficient visual evidence yields UNKNOWN.
- OCR is best-effort and may fail on small, blurred, or stylised name tags.
- DXcam requires the game to be visible on the primary monitor and typically works best in borderless/windowed mode.
- GPU usage readout requires `nvidia-smi` on PATH.

## Boundaries

This application performs external visual analysis of the screen only. It does not implement exploits, memory reading, anti-cheat bypasses, aimbots, or automated firing.
