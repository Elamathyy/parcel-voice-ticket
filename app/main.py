"""FastAPI entry point for the first audio-to-ticket milestone."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
import logging

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from .audio import FORMATS, InvalidAudio, extract_audio, transcribe
from .store import create_ticket, list_tickets

app = FastAPI(title="Parcel Voice Ticket", version="0.1.0")
ROOT = Path(__file__).resolve().parent.parent
MAX_BYTES = 25 * 1024 * 1024
processing = Lock()
log = logging.getLogger(__name__)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "web" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "stage": "audio-to-ticket"}


@app.get("/tickets")
def tickets():
    return list_tickets()


@app.post("/tickets", status_code=201)
def upload(file: UploadFile = File(...)):
    extension = Path(file.filename or "").suffix.lower()
    if extension not in FORMATS:
        file.file.close()
        raise HTTPException(415, "Use MP4, MOV, M4A, WAV or MP3.")
    if not processing.acquire(blocking=False):
        file.file.close()
        raise HTTPException(429, "Another upload is being processed. Try again shortly.")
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
            extract_audio(source, audio, extension)
            transcript, language = transcribe(audio)
            return create_ticket(transcript, language)
    except InvalidAudio as exc:
        raise HTTPException(422, str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        log.exception("Ticket processing failed")
        raise HTTPException(503, "Processing failed. Check the server log and model download.") from exc
    finally:
        file.file.close()
        processing.release()
