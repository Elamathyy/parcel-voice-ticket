import io
import wave

import pytest
from fastapi.testclient import TestClient

from app import main, store
from app.audio import InvalidAudio, extract_audio


def wav_bytes(seconds=1):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(b"\x00\x00" * 16000 * seconds)
    return buffer.getvalue()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "tickets.sqlite3")
    return TestClient(main.app)


def test_create_and_list_ticket(client, monkeypatch):
    monkeypatch.setattr(main, "transcribe", lambda _: ("The parcel is torn.", "en"))
    response = client.post("/tickets", files={"file": ("parcel.wav", wav_bytes(), "audio/wav")})
    assert response.status_code == 201
    ticket = response.json()
    assert ticket["transcript"] == "The parcel is torn."
    assert ticket["needs_human_review"] is True
    assert client.get("/tickets").json()[0]["id"] == ticket["id"]


def test_invalid_uploads(client, monkeypatch):
    assert client.post("/tickets", files={"file": ("bad.exe", b"x")}).status_code == 415
    assert client.post("/tickets", files={"file": ("empty.wav", b"")}).status_code == 400
    monkeypatch.setattr(main, "MAX_BYTES", 4)
    assert client.post("/tickets", files={"file": ("large.wav", b"12345")}).status_code == 413


def test_invalid_audio(client):
    assert client.post("/tickets", files={"file": ("fake.wav", b"not a wave")}).status_code == 422


def test_duration_limit(tmp_path):
    source = tmp_path / "long.wav"
    source.write_bytes(wav_bytes(61))
    with pytest.raises(InvalidAudio, match="60 seconds"):
        extract_audio(source, tmp_path / "out.wav", ".wav")


def test_empty_transcript_requires_review(client, monkeypatch):
    monkeypatch.setattr(main, "transcribe", lambda _: ("", "en"))
    response = client.post("/tickets", files={"file": ("silence.wav", wav_bytes())})
    assert response.status_code == 201
    assert response.json()["needs_human_review"] is True
    assert "No speech" in response.json()["summary"]
