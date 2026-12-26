"""FastAPI entry point for the first audio-to-ticket milestone."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
import logging
import os
import json
from urllib.request import urlopen

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .audio import FORMATS, InvalidAudio, MissingAudio, extract_audio, transcribe
from .store import create_ticket, list_tickets, evidence_file, review_ticket
from .vision import VIDEO_EXTENSIONS, MODEL_PATH, sample_evidence, discard_evidence
from .ticket_ai import build_draft, Priority
from pydantic import BaseModel, Field

app = FastAPI(title="Parcel Voice Ticket", version="1.0.0")
ROOT = Path(__file__).resolve().parent.parent
app.mount("/assets", StaticFiles(directory=ROOT / "web" / "assets"), name="assets")
MAX_BYTES = 25 * 1024 * 1024
processing = Lock()
log = logging.getLogger(__name__)


@app.get("/", include_in_schema=False)
@app.get("/workspace", include_in_schema=False)
def home():
    return FileResponse(ROOT / "web" / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/health")
def health():
    llm_ready = False
    try:
        url = os.getenv("PARCEL_OLLAMA_URL", "http://127.0.0.1:11435").rstrip("/")
        with urlopen(url + "/api/tags", timeout=2) as response:
            models = json.load(response).get("models", [])
        name = os.getenv("PARCEL_OLLAMA_MODEL", "llama3.2:3b")
        llm_ready = any(m.get("name") == name for m in models)
    except (OSError, ValueError):
        pass
    return {"status": "ok", "damage_model_configured": MODEL_PATH.is_file(), "ollama_ready": llm_ready}


@app.get("/tickets")
def tickets():
    return list_tickets()


@app.get("/tickets/{ticket_id}/evidence/{index}")
def evidence(ticket_id: int, index: int):
    path = evidence_file(ticket_id, index)
    if path is None:
        raise HTTPException(404, "Evidence not found.")
    return FileResponse(path, media_type="image/jpeg")


class ReviewUpdate(BaseModel):
    priority: Priority
    note: str = Field(default="", max_length=500)


@app.patch("/tickets/{ticket_id}/review")
def review(ticket_id: int, body: ReviewUpdate):
    ticket = review_ticket(ticket_id, body.priority, body.note)
    if ticket is None:
        raise HTTPException(404, "Ticket not found.")
    return ticket


@app.post("/tickets", status_code=201)
def upload(file: UploadFile = File(...)):
    extension = Path(file.filename or "").suffix.lower()
    if extension not in FORMATS:
        file.file.close()
        raise HTTPException(415, "Use MP4, MOV, M4A, WAV or MP3.")
    if not processing.acquire(blocking=False):
        file.file.close()
        raise HTTPException(429, "Another upload is being processed. Try again shortly.")
    frames = []
    saved = False
    try:
        with TemporaryDirectory(prefix="parcel-") as directory:
            source = Path(directory) / ("upload" + extension)
            audio = Path(directory) / "audio.wav"
            size = 0
            with source.open("wb") as output:
                while block := file.file.read(1024 * 1024):
                    size += len(block)
                    if size > MAX_BYTES:
                        raise HTTPException(413, "File exceeds the 25 MB limit.")
                    output.write(block)
            if not size:
                raise HTTPException(400, "The uploaded file is empty.")
            try:
                extract_audio(source, audio, extension)
                transcript, language = transcribe(audio)
            except MissingAudio:
                if extension not in VIDEO_EXTENSIONS:
                    raise
                transcript, language = "", "und"
            model_available = False
            if extension in VIDEO_EXTENSIONS:
                frames, model_available = sample_evidence(source)
            details = build_draft(transcript, frames, model_available)
            details["evidence"] = frames
            ticket = create_ticket(transcript, language, details)
            saved = True
            return ticket
    except (InvalidAudio, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        log.exception("Ticket processing failed")
        raise HTTPException(503, "Processing failed. Check the server log and model download.") from exc
    finally:
        if not saved:
            discard_evidence(frames)
        file.file.close()
        processing.release()
