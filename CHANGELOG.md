# Changelog

## 1.1.0 — Reliability and diagnostics

- Settings now auto-save on change, validate ranges, and recover from corrupted files (backup preserved).
- Vision worker uses configurable capture FPS and respects track history length.
- Improved worker lifecycle: prevents duplicates, better shutdown, error signals to UI.
- Added DIAGNOSTICS tab with live uptime, CPU/RAM, last-frame timings, and JSON export.
- Added ABOUT tab.
- Capture FPS control on TUNING tab.
- Structured logging retained; clearer error dialogs.
- Basic unit tests for config and vision data structures.
- GitHub Actions CI workflow added.
- PyInstaller spec included (build not executed here; test on Windows).
- Improved launcher with dependency and version checks.

## 1.0.0 — Major rewrite

- Modular package, tracking kinematics, model switcher, training pipeline.

## Known limitations

- Default detector remains generic COCO person model until a custom Entrenched model is trained.
- Radar is screen-relative only.
- Team labels are colour cues only.
- Full GUI and hardware tests require a Windows machine with dependencies.
- PyInstaller executable has not been built or tested in this repository.
