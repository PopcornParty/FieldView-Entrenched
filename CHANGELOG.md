# Changelog

## 1.2.0 — Reliability and packaging

- Removed `|| true` from CI; tests and lint must pass.
- Gap-tolerant tracking with configurable expiry (temporary detection gaps no longer drop IDs immediately).
- Coordinate validation rejects invalid or off-screen boxes.
- Cooperative worker shutdown (removed unsafe `terminate()`).
- Background resource monitoring so the UI thread never blocks on nvidia-smi.
- Path handling works from source and frozen builds; directories with spaces supported by launcher.
- Model existence check before starting scanner (except default yolov8n.pt which is auto-downloaded).
- Expanded unit tests for config and tracking logic.
- Windows build workflow added (`.github/workflows/build.yml`).
- Improved diagnostics with last-capture time, model status, and error history.

## 1.1.0 — Reliability and diagnostics

- Auto-save settings, validation, diagnostics tab, About tab.

## 1.0.0 — Major rewrite

- Modular package, tracking kinematics, model switcher, training pipeline.

## Known limitations

- Default detector remains generic COCO person model until a custom Entrenched model is trained.
- Radar is strictly screen-relative.
- Full GUI and hardware tests require a Windows machine.
- Standalone executable is built by GitHub Actions on demand; not pre-uploaded as a release asset.
