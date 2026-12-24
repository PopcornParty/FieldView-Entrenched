# Changelog

## 1.0.0 — Major rewrite

- Restructured into a proper Python package (`src/fieldview`).
- Added persistent tracking kinematics: velocity, speed, and 8-way direction.
- Improved team classification with explicit UNCERTAIN class and stricter thresholds.
- OCR rate-limiting and graceful fallback.
- Configurable overlay: boxes, names, confidence, velocity, trails, radar (size/position), crosshair.
- Settings saved to `config/settings.json` between launches.
- Model switcher supporting custom `.pt` files placed in `models/`.
- Custom training pipeline (`python -m fieldview.train`) with dataset helper.
- Resource monitoring (CPU always, GPU via nvidia-smi when available).
- Structured logging to `logs/fieldview.log`.
- Cleaner shutdown and error reporting.
- Updated one-click launcher and documentation.

## Known limitations

- Default detector remains a generic COCO person model until the user trains a custom Entrenched model.
- Radar is strictly screen-relative; no off-screen inference.
- Team labels are colour cues only and never guessed.
- Hotkey system not yet implemented (control panel only).
- Full automated test suite not included; manual verification on Windows is required.
