# FIELDVIEW — Entrenched Live Visual Overlay

External Windows desktop application that analyses the visible screen and draws a separate always-on-top overlay. It does not modify Roblox, inject code, read game memory, or automate any input.

## Features

- Continuous desktop capture (DXcam, configurable FPS).
- YOLO person detection with ByteTrack persistent IDs.
- Gap-tolerant tracking with configurable expiry.
- Per-track velocity, speed, and compass direction.
- Conservative colour-based team cues (FRIEND / OPPONENT / UNCERTAIN / UNKNOWN).
- Optional RapidOCR name-tag reading.
- Transparent overlay with boxes, labels, trails, screen-relative radar, optional crosshair.
- Auto-saving validated settings with corruption recovery.
- Background resource monitoring (CPU, RAM, GPU when available).
- Diagnostics tab with real frame timings and JSON export.
- Custom training pipeline.

## Installation (Windows 10/11)

### Option A — Source (recommended for development)

1. Install **Python 3.11 x64** from python.org and tick “Add Python to PATH”.
2. Clone or download this repository.
3. Double-click `START_HERE.bat`.

The launcher creates a `.venv`, installs dependencies, and starts the application. First model load downloads YOLOv8n weights.

### Option B — Standalone executable

A Windows build workflow is provided (`.github/workflows/build.yml`). On a tagged release or manual dispatch it produces a `FieldView-Windows` artifact. Download the artifact from the Actions tab, extract it, and run `FieldView.exe`.

The executable has not been pre-built in this repository. Trigger the workflow or build locally:

```bat
pip install -r requirements.txt pyinstaller
pyinstaller fieldview.spec
```

The result is in `dist/FieldView/`.

## Usage

1. Open Entrenched in windowed or borderless mode on the primary monitor.
2. Click **START LIVE SCAN**, then **SHOW OVERLAY**.
3. Adjust confidence, capture FPS, and visual options.
4. Use the DIAGNOSTICS tab to monitor performance and export reports.
5. Place custom `.pt` models in the `models/` folder next to the application and select them on the MODELS tab.

## Training

See `TRAINING.md`.

## Testing

```bat
pip install pytest numpy
PYTHONPATH=src pytest tests/ -v
```

Hardware-dependent paths (DXcam capture, YOLO inference, full GUI) are not covered by the unit tests.

## Limitations

- Default model is a general COCO person detector. Roblox avatars often require a custom trained model.
- Radar is screen-relative only.
- Team labels are tentative colour cues.
- DXcam works best with the game visible on the primary monitor in borderless/windowed mode.
- Full end-to-end testing requires a real Windows environment with a GPU.

## Boundaries

External visual analysis only. No injection, memory reading, anti-cheat bypasses, or automated input.
