# Training a custom Entrenched character detector

The bundled YOLOv8n model is trained on COCO “person” images. Roblox avatars are stylised and often require a fine-tuned model.

## 1. Collect data

- Capture screenshots of Entrenched gameplay (windowed/borderless recommended).
- Include varied camera distances, lighting, and character sizes.
- Aim for at least 300–500 annotated images for a usable starting model; more is better.

## 2. Annotate

Use any YOLO-compatible tool:

- [labelImg](https://github.com/HumanSignal/labelImg)
- CVAT
- Roboflow

Draw a single class bounding box around each visible player character. Export in YOLO format (class index 0).

## 3. Dataset layout

```
datasets/entrenched/
  images/train/   image1.jpg
  images/val/     image2.jpg
  labels/train/   image1.txt
  labels/val/     image2.txt
```

Each label file contains lines of the form:

```
0 x_center y_center width height
```

(all values normalised 0–1).

## 4. Train

From the project root (with the virtual environment activated):

```bat
python -m fieldview.train --data datasets/entrenched --epochs 80 --device 0
```

- `--device 0` uses the first CUDA GPU (RTX recommended).
- Use `--device cpu` if no NVIDIA GPU is available (much slower).
- Checkpoints and plots appear under `models/entrenched/`.
- The best weights are copied to `models/entrenched_best.pt`.

## 5. Use the model

Restart FIELDVIEW. The new `.pt` file appears in the MODELS tab. Select it and restart the live scanner.

## Evaluation

After training, Ultralytics writes precision, recall, and mAP metrics to the run folder. Inspect `results.csv` and the validation images. A usable model for this application typically shows high precision (few false positives) even if recall is moderate, because false boxes are more distracting than missed detections.

## Notes

- Training has not been executed in this distribution. You must run the script on your own labelled data.
- Keep the training data private and obtained only from authorised gameplay.
- The same pipeline can be extended later for a separate name-tag classifier if desired.
