import csv
from pathlib import Path

import cv2
import numpy as np
import pytest

from app import vision
from app.audio import MissingAudio, extract_audio
from app.ticket_ai import build_draft
from tools.prepare_dataset import prepare
from tools.wer import edit_distance, score


def test_video_without_audio(tmp_path, monkeypatch):
    video = tmp_path / "video.mp4"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 10, (160, 120))
    if not writer.isOpened():
        pytest.skip("MP4 encoder unavailable")
    for _ in range(12):
        writer.write(np.full((120, 160, 3), 120, dtype=np.uint8))
    writer.release()
    with pytest.raises(MissingAudio):
        extract_audio(video, tmp_path / "audio.wav", ".mp4")
    monkeypatch.setattr(vision, "EVIDENCE_DIR", tmp_path / "evidence")
    monkeypatch.setattr(vision, "detector", lambda: None)
    frames, available = vision.sample_evidence(video)
    assert not available and frames
    assert all((vision.EVIDENCE_DIR / f["file"]).is_file() for f in frames)
    vision.discard_evidence(frames)
    assert not any(vision.EVIDENCE_DIR.rglob("*.jpg"))


def test_dataset_group_split_and_validation(tmp_path):
    manifest = tmp_path / "manifest.csv"
    with manifest.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["image", "label", "group_id"])
        for group in range(6):
            for frame in range(2):
                image = f"{group}-{frame}.jpg"
                label = f"{group}-{frame}.txt"
                (tmp_path / image).write_bytes(image.encode())
                (tmp_path / label).write_text("0 0.5 0.5 0.2 0.2", encoding="utf-8")
                writer.writerow([image, label, str(group)])
    output = tmp_path / "prepared"
    counts = prepare(manifest, output)
    assert sum(counts.values()) == 6
    assert len(list((output / "images").rglob("*.jpg"))) == 12
    assert (output / "data.yaml").is_file()


def test_wer(tmp_path):
    path = tmp_path / "speech.csv"
    path.write_text("reference,hypothesis\nbox is torn,box is wet\n", encoding="utf-8")
    assert edit_distance(["a"], ["a", "b"]) == 1
    assert score(path)["WER"] == pytest.approx(1 / 3)


def test_no_model_flags_and_never_claims_visual_detection(monkeypatch):
    # Avoid any network call while checking the conservative fallback.
    import langchain_ollama
    def unavailable(*args, **kwargs):
        raise RuntimeError("offline")
    monkeypatch.setattr(langchain_ollama, "ChatOllama", unavailable)
    draft = build_draft("The box is torn.", [], False)
    assert draft["needs_human_review"]
    assert draft["detected_damage_types"] == []
    assert draft["reported_damage_types"] == ["torn"]
    assert draft["generation"] == "fallback"
