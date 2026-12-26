"""Sample video frames and run a *custom* parcel-damage detector when configured."""
from functools import lru_cache
from pathlib import Path
import os
import uuid

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE_DIR = ROOT / "data" / "evidence"
LABELS = {"torn", "crushed", "wet"}
VIDEO_EXTENSIONS = {".mp4", ".mov"}
MODEL_PATH = Path(os.environ.get("PARCEL_YOLO_MODEL", str(ROOT / "models" / "damage" / "best.pt")))


@lru_cache(maxsize=1)
def detector():
    if not MODEL_PATH.is_file():
        return None
    from ultralytics import YOLO
    model = YOLO(str(MODEL_PATH))
    names = set(model.names.values())
    if names != LABELS:
        raise ValueError("Damage model must have exactly the labels torn, crushed and wet.")
    return model


def sample_evidence(video: Path):
    """Return saved frame metadata and detector availability. No COCO labels are treated as damage."""
    import cv2

    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise ValueError("Video could not be opened.")
    frames = []
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        count = capture.get(cv2.CAP_PROP_FRAME_COUNT)
        if fps <= 0 or count <= 0:
            raise ValueError("Video frame timing is unavailable.")
        duration = count / fps
        if duration > 60.5:
            raise ValueError("Video must be at most 60 seconds long.")
        model = detector()
        samples = min(12, int(count))
        for i in range(samples):
            frame_number = round((int(count) - 1) * (i + 0.5) / samples)
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
            ok, frame = capture.read()
            if not ok:
                continue
            h, w = frame.shape[:2]
            if max(h, w) > 960:
                scale = 960 / max(h, w)
                frame = cv2.resize(frame, (round(w * scale), round(h * scale)))
            detections = []
            if model is not None:
                result = model.predict(frame, conf=0.25, verbose=False,
                                       device=os.getenv("PARCEL_YOLO_DEVICE", "cpu"))[0]
                if result.boxes is not None:
                    for box in result.boxes:
                        label = model.names[int(box.cls.item())]
                        confidence = float(box.conf.item())
                        xyxy = [round(float(x), 1) for x in box.xyxy[0].tolist()]
                        detections.append({"label": label, "confidence": round(confidence, 3), "box": xyxy})
                        x1, y1, x2, y2 = map(int, xyxy)
                        cv2.rectangle(frame, (x1, y1), (x2, y2), (30, 195, 125), 2)
                        cv2.putText(frame, f"{label} {confidence:.2f}", (x1, max(18, y1-5)),
                                    cv2.FONT_HERSHEY_SIMPLEX, .55, (30, 195, 125), 2)
            frames.append((frame_number / fps, frame, detections))
    finally:
        capture.release()
    # Prefer frames with detections. Without a model these are review samples only.
    frames.sort(key=lambda item: max((d["confidence"] for d in item[2]), default=0), reverse=True)
    folder = EVIDENCE_DIR / uuid.uuid4().hex
    evidence = []
    if frames:
        folder.mkdir(parents=True, exist_ok=True)
    for timestamp, frame, detections in frames[:4]:
        filename = f"{len(evidence)}.jpg"
        if cv2.imwrite(str(folder / filename), frame):
            evidence.append({"file": f"{folder.name}/{filename}", "seconds": round(timestamp, 2),
                             "detections": detections})
    return evidence, model is not None


def discard_evidence(evidence):
    """Remove only files created for a failed request."""
    for frame in evidence:
        path = (EVIDENCE_DIR / frame["file"]).resolve()
        if path.is_relative_to(EVIDENCE_DIR.resolve()) and path.is_file():
            path.unlink()
            try:
                path.parent.rmdir()
            except OSError:
                pass
