# Parcel Voice Ticket

Phase 1 milestone for a video complaint assistant. Upload a short audio or video file, extract its audio with FFmpeg, transcribe it locally with faster-whisper, and save a reviewable ticket in SQLite.

## Windows setup

Install Python 3.11 (64-bit), then open PowerShell in this folder.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

Open http://127.0.0.1:8010/ or http://127.0.0.1:8010/docs. The first upload downloads the multilingual Whisper base model. The CPU int8 setting works without CUDA. FFmpeg is supplied by imageio-ffmpeg on supported Windows wheels.

Record a short fictional complaint on your phone, copy it to the laptop and upload it. Try “The box arrived torn and the item is damaged.” Check the transcript and ticket. The summary is a short transcript extract in this phase. Every ticket requires review.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests exercise real FFmpeg decoding and SQLite with transcription mocked. To test Whisper itself, upload a recording through the page.

## Boundaries

- Supports MP4, MOV, M4A, WAV and MP3 up to 25 MB and 60 seconds of audio. The decoder checks the actual stream.
- Missing or unreadable audio returns a clear error. Empty transcripts create a review ticket.
- Uploads are temporary. Only the transcript and ticket metadata are stored in `data/tickets.sqlite3`. Use fictional data.
- This local prototype has no authentication or production upload gateway. Keep it bound to 127.0.0.1.
- Damage detection, evidence frames, priority generation, LangChain and Ollama belong to later phases. No model accuracy has been measured here.

## Planned phases

1. Audio upload, transcription and SQLite tickets.
2. Label parcel images, split by source video, train YOLO and measure precision, recall and mAP.
3. Combine evidence with Ollama using LangChain, validate structured output, extend the dashboard and evaluate transcription WER.

## References

- [FastAPI file uploads](https://fastapi.tiangolo.com/tutorial/request-files/)
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
