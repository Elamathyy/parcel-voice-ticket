# Parcel Voice Ticket

## Public interactive demo

[Open the hosted review demo](https://parcel-voice-ticket-elamathy.netlify.app/). This lightweight Netlify demo accepts fictional transcripts and reviewer-selected evidence, then calls a rule-based ticket endpoint. It does not run Whisper, YOLO or Ollama. Use the local application below for the complete pipeline.

The demo source is in `public-demo/` and its Netlify function is in `public-demo/netlify/functions/`.

A local video-complaint workspace. Upload a short recording, transcribe speech with faster-whisper, sample video frames, optionally run a custom YOLO damage detector, and draft a structured ticket with LangChain and Ollama. SQLite stores the ticket and selected evidence frames.

## Current capability

The application, training tools and evaluation scripts are implemented. **A trained parcel-damage model and verified evaluation data are not included.** Without `models/damage/best.pt`, the dashboard displays sampled frames and flags the missing model. It never treats generic COCO detections as parcel damage. Every ticket requires human review.

## Architecture

```text
Upload -> type / size / duration checks
       -> FFmpeg audio -> Whisper transcript
       -> OpenCV frame sampling -> custom YOLO (if configured)
       -> LangChain + local Ollama -> validated ticket draft
       -> SQLite + selected evidence frames -> review dashboard
```

Audio-only uploads have no visual evidence. A video without audio can still create a review ticket. Invalid model output or an unavailable LLM falls back to a transcript extract and marks the reason for review. Damage reported in speech is displayed separately from visual detections. Priority is a suggestion.

Open a ticket to inspect its frames and transcript, confirm the priority, and save a human review note. Use only trusted YOLO checkpoints because model files can contain executable serialized data.

## Windows setup

Use 64-bit Python 3.11. From this folder in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\start.ps1
```

Open http://127.0.0.1:8010/ and http://127.0.0.1:8010/docs. If PowerShell blocks script execution, use the manual commands below. The first Whisper request downloads its public model. FFmpeg comes from the imageio-ffmpeg package.

The start script uses Ollama on port 11435. On this workstation it can reuse `D:\RuleCheckLocal\ollama\ollama.exe` and `D:\RuleCheckLocal\models`. On another machine install [Ollama](https://ollama.com/download/windows), then pull the model in a separate PowerShell window:

```powershell
$env:OLLAMA_HOST = "127.0.0.1:11435"
ollama pull llama3.2:3b
```

If Ollama is already running, set `PARCEL_OLLAMA_URL` to its local address and start the API manually:

```powershell
$env:PARCEL_OLLAMA_URL = "http://127.0.0.1:11435"
$env:LANGSMITH_TRACING = "false"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

The CPU PyTorch install works for the app. For GPU training, install a matching CUDA PyTorch build in a separate environment using the [official selector](https://pytorch.org/get-started/locally/). Check `python -c "import torch; print(torch.cuda.is_available())"` before using `--device 0`. Whisper currently uses CPU int8.

## Upload limits and privacy

MP4, MOV, M4A, WAV and MP3 uploads are limited to 25 MB and 60 seconds. Up to 12 frames are sampled and up to four are stored. Upload files are temporary. Transcripts, ticket metadata and selected frames persist under `data/`, which is ignored by Git. Use fictional or authorized recordings and apply your own retention policy. The local API has no authentication. Do not expose it publicly without authentication, TLS, request limits at a reverse proxy and a retention policy.

## Label and prepare damage data

1. Collect authorized parcel videos or photos. Assign each parcel/video a stable group ID. If multiple videos show the same parcel, use the same ID for all of them.
2. In CVAT or Label Studio, draw bounding boxes around visible damage. Use exactly `torn`, `crushed`, `wet` in that order. Label only visible evidence. Include intact parcels as negative examples with empty label files.
3. Export YOLO detection labels. Each line is `class_id x_center y_center width height`, with coordinates normalized to 0–1. Check the export's class order.
4. Create a CSV manifest next to your images and labels, for example:

```csv
image,label,group_id
images/parcel001_frame01.jpg,labels/parcel001_frame01.txt,parcel001
images/parcel001_frame02.jpg,labels/parcel001_frame02.txt,parcel001
images/parcel002_frame01.jpg,labels/parcel002_frame01.txt,parcel002
```

Use at least three independent groups. Include enough examples of every class in each split to make evaluation meaningful. The preparation script checks labels and duplicate image hashes, and splits whole groups with a fixed seed. It cannot discover all near-duplicates or incorrect group IDs. Review `groups.json` and class coverage before training.

To extract frames before annotation, run the following with a real video path:

```powershell
.\.venv\Scripts\python.exe -m tools.extract_frames "C:\\path\\parcel.mp4" --group-id parcel001 --output datasets/parcel001 --every 2
```

This creates images and a manifest. It deliberately leaves label files absent until annotation. Combine manifests with paths relative to the final manifest location after exporting labels.

```powershell
.\.venv\Scripts\python.exe -m tools.prepare_dataset datasets/manifest.csv datasets/prepared
.\.venv\Scripts\python.exe -m tools.train_damage train --data datasets/prepared/data.yaml --weights yolo11n.pt --epochs 50 --batch 4 --device cpu
.\.venv\Scripts\python.exe -m tools.train_damage test --data datasets/prepared/data.yaml --weights runs/damage/train/weights/best.pt --device cpu
```

Ultralytics may download the pretrained `yolo11n.pt` weights. Use the actual `best.pt` path printed after training if the run directory has a suffix. Test only after choosing the model with validation data. The test command writes precision, recall, mAP50 and mAP50–95 to `runs/damage-test.json`. Copy the trained checkpoint to `models/damage/best.pt`, or set `PARCEL_YOLO_MODEL` to its absolute path, and restart the API. Set `PARCEL_YOLO_DEVICE=0` only in a CUDA-enabled environment.

The [New Box Dataset](https://universe.roboflow.com/damages-intact-box-dataset/new-box-dataset) lists torn and crushed boxes under CC BY 4.0. Its leaking class is not automatically equivalent to wet. Verify rights, source-group provenance and labels before using it. No external dataset or damage accuracy is claimed here.

## Speech evaluation

Prepare a UTF-8 CSV with `reference,hypothesis` columns. Use human reference transcripts and the actual Whisper outputs from held-out recordings. Then run:

```powershell
.\.venv\Scripts\python.exe -m tools.wer datasets/speech-eval.csv
```

WER is total word insertions, deletions and substitutions divided by reference words. This implementation ignores punctuation and case. No WER has been measured on a representative dataset.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

Tests cover upload validation, FFmpeg decoding, missing audio, SQLite, frame sampling, grouped splits, fallback behavior and WER. Unit tests do not establish model accuracy. For a real smoke test, upload a short fictional recording and inspect the transcript, evidence and review reasons.

## Local Docker deployment

With Docker Compose installed:

```powershell
docker compose up --build -d
docker compose exec ollama ollama pull llama3.2:3b
```

Open http://127.0.0.1:8010/. The first request downloads Whisper. The compose setup binds the web port to loopback. Copy your trained model into `models/damage/best.pt` before starting. Container startup and GPU passthrough have not been verified on this workstation.

## References

- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
- [FastAPI uploads](https://fastapi.tiangolo.com/tutorial/request-files/)
- [Ultralytics training](https://docs.ultralytics.com/modes/train/)
- [LangChain chat integrations](https://docs.langchain.com/oss/python/integrations/chat)
- [Ollama quickstart](https://docs.ollama.com/quickstart)

Check the licenses of model weights and libraries before distributing a product. Llama weights have their own license terms.
