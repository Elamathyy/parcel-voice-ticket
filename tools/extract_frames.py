"""Extract frames for human annotation, preserving the parcel group ID."""
import argparse
import csv
from pathlib import Path
import re


def extract(video: Path, group_id: str, output: Path, every: float = 2.0):
    import cv2
    if not re.fullmatch(r"[A-Za-z0-9_-]+", group_id) or every <= 0:
        raise ValueError("Use a simple group ID and a positive sampling interval.")
    if output.exists():
        raise ValueError("Output already exists. Choose a new folder.")
    capture = cv2.VideoCapture(str(video))
    try:
        fps, count = capture.get(cv2.CAP_PROP_FPS), capture.get(cv2.CAP_PROP_FRAME_COUNT)
        if not capture.isOpened() or fps <= 0 or count <= 0:
            raise ValueError("Video or frame timing could not be read.")
        output.mkdir(parents=True)
        (output / "images").mkdir()
        (output / "labels").mkdir()
        rows = []
        for number in range(0, int(count), max(1, round(fps * every))):
            capture.set(cv2.CAP_PROP_POS_FRAMES, number)
            ok, frame = capture.read()
            if not ok:
                continue
            stem = f"{group_id}_{number:07d}"
            image, label = f"images/{stem}.jpg", f"labels/{stem}.txt"
            if not cv2.imwrite(str(output / image), frame):
                raise OSError("Could not write extracted frame.")
            rows.append((image, label, group_id))
        with (output / "manifest.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["image", "label", "group_id"])
            writer.writerows(rows)
        # Label files are deliberately absent until a human annotates the frames.
        return len(rows)
    finally:
        capture.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("--group-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--every", type=float, default=2)
    args = parser.parse_args()
    print("Frames extracted:", extract(args.video, args.group_id, args.output, args.every))
