"""Train or evaluate a custom YOLO detector on a prepared, grouped dataset."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["train", "test"])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--weights", required=True, help="Pretrained YOLO weights or a trained best.pt")
    parser.add_argument("--device", default="cpu", help="cpu or CUDA device index, e.g. 0")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--output", type=Path, default=Path("runs/damage-test.json"))
    args = parser.parse_args()
    if not args.data.is_file():
        parser.error("Dataset YAML not found.")
    from ultralytics import YOLO
    model = YOLO(args.weights)
    if args.action == "train":
        model.train(data=str(args.data.resolve()), epochs=args.epochs, batch=args.batch,
                    device=args.device, imgsz=640, workers=0, seed=42, project="runs/damage")
        print("Best weights:", model.trainer.best)
    else:
        metrics = model.val(data=str(args.data.resolve()), split="test", device=args.device,
                            batch=args.batch, workers=0, imgsz=640)
        report = {"precision": float(metrics.box.mp), "recall": float(metrics.box.mr),
                  "mAP50": float(metrics.box.map50), "mAP50_95": float(metrics.box.map)}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
