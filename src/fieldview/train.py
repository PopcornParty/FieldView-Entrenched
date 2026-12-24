"""Custom YOLO training pipeline for Roblox Entrenched characters.

Usage:
  1. Collect screenshots of Entrenched gameplay (windowed/borderless).
  2. Annotate bounding boxes around player characters using a tool such as
     labelImg, CVAT, or Roboflow. Export in YOLO format.
  3. Organize the dataset:

       datasets/entrenched/
         images/train/   *.jpg|png
         images/val/
         labels/train/   *.txt   (YOLO class 0 = character)
         labels/val/

  4. Run:
       python -m fieldview.train --data datasets/entrenched/data.yaml --epochs 80 --device 0

The script writes checkpoints to models/ and a best.pt that can be selected
in the application Models tab.
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

log = logging.getLogger("fieldview.train")


def build_data_yaml(dataset_root: Path) -> Path:
    yaml_path = dataset_root / "data.yaml"
    content = f"""path: {dataset_root.resolve()}
train: images/train
val: images/val
names:
  0: character
"""
    yaml_path.write_text(content, encoding="utf-8")
    return yaml_path


def train(data: str, epochs: int = 80, imgsz: int = 640, device: str = "0", batch: int = 16, name: str = "entrenched"):
    from ultralytics import YOLO

    data_path = Path(data)
    if not data_path.exists():
        raise FileNotFoundError(f"Dataset YAML not found: {data}")

    model = YOLO("yolov8n.pt")  # start from COCO person weights
    log.info("Starting training on %s (epochs=%d, device=%s)", data, epochs, device)
    results = model.train(
        data=str(data_path),
        epochs=epochs,
        imgsz=imgsz,
        device=device,
        batch=batch,
        name=name,
        project="models",
        exist_ok=True,
        patience=20,
        save=True,
        plots=True,
    )
    best = Path("models") / name / "weights" / "best.pt"
    if best.exists():
        dest = Path("models") / f"{name}_best.pt"
        dest.write_bytes(best.read_bytes())
        log.info("Best checkpoint copied to %s", dest)
    return results


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    parser = argparse.ArgumentParser(description="Train a FIELDVIEW character detector")
    parser.add_argument("--data", required=True, help="Path to data.yaml or dataset root")
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default="0", help="CUDA device or 'cpu'")
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--name", default="entrenched")
    args = parser.parse_args()

    data = args.data
    p = Path(data)
    if p.is_dir():
        data = str(build_data_yaml(p))
    train(data, args.epochs, args.imgsz, args.device, args.batch, args.name)


if __name__ == "__main__":
    main()
