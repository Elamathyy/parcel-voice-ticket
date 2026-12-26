"""Create YOLO splits by source group from a CSV manifest of human annotations."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import random
import shutil

CLASSES = ["torn", "crushed", "wet"]


def validate_label(path):
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue  # Empty label files represent reviewed negative images.
        values = line.split()
        if len(values) != 5 or values[0] not in {"0", "1", "2"}:
            raise ValueError(f"Invalid YOLO row in {path}")
        x, y, w, h = map(float, values[1:])
        if not (0 < w <= 1 and 0 < h <= 1 and w/2 <= x <= 1-w/2 and h/2 <= y <= 1-h/2):
            raise ValueError(f"Invalid normalized bounding box in {path}")


def prepare(manifest: Path, output: Path):
    if output.exists():
        raise ValueError("Output already exists. Choose a new directory.")
    with manifest.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or not {"image", "label", "group_id"} <= rows[0].keys():
        raise ValueError("Manifest requires image,label,group_id columns.")
    groups = set()
    seen = {}
    checked = []
    for row in rows:
        group = row["group_id"].strip()
        image = (manifest.parent / row["image"]).resolve()
        label = (manifest.parent / row["label"]).resolve()
        if not group or not image.is_file() or not label.is_file():
            raise ValueError("Each row needs an existing image, label and group_id.")
        if image.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            raise ValueError(f"Unsupported image: {image}")
        digest = hashlib.sha256(image.read_bytes()).hexdigest()
        if digest in seen:
            raise ValueError(f"Duplicate image in manifest: {image}")
        seen[digest] = group
        validate_label(label)
        groups.add(group)
        checked.append((image, label, group))
    if len(groups) < 3:
        raise ValueError("At least three independent parcel/video groups are required.")
    ordered = sorted(groups)
    random.Random(42).shuffle(ordered)
    n_test = max(1, round(len(ordered) * .15))
    n_val = max(1, round(len(ordered) * .15))
    split = {g: "test" if i < n_test else "val" if i < n_test+n_val else "train"
             for i, g in enumerate(ordered)}
    output.mkdir(parents=True)
    for name in ("train", "val", "test"):
        (output / "images" / name).mkdir(parents=True)
        (output / "labels" / name).mkdir(parents=True)
    for i, (image, label, group) in enumerate(checked):
        name = split[group]
        stem = f"{i:07d}"
        shutil.copy2(image, output / "images" / name / (stem + image.suffix.lower()))
        shutil.copy2(label, output / "labels" / name / (stem + ".txt"))
    # JSON is valid YAML and avoids a separate YAML dependency.
    config = {"path": str(output.resolve()), "train": "images/train", "val": "images/val",
              "test": "images/test", "names": dict(enumerate(CLASSES))}
    (output / "data.yaml").write_text(json.dumps(config, indent=2), encoding="utf-8")
    (output / "groups.json").write_text(json.dumps(split, indent=2), encoding="utf-8")
    return {name: sum(s == name for s in split.values()) for name in ("train", "val", "test")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print("Groups:", prepare(args.manifest, args.output))
