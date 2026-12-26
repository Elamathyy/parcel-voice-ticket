"""Decode supported uploads to mono 16 kHz WAV and transcribe locally."""
from functools import lru_cache
from pathlib import Path
import subprocess
import wave

MAX_SECONDS = 60
FORMATS = {".mp4": "mov", ".mov": "mov", ".m4a": "mov", ".wav": "wav", ".mp3": "mp3"}


class InvalidAudio(ValueError):
    """The upload cannot be decoded within the supported limits."""


class MissingAudio(InvalidAudio):
    """A valid video may have no audio stream."""


def extract_audio(source: Path, destination: Path, extension: str) -> None:
    import imageio_ffmpeg

    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-hide_banner", "-loglevel", "error",
        "-protocol_whitelist", "file,pipe", "-f", FORMATS[extension], "-i", str(source),
        "-map", "0:a:0", "-t", str(MAX_SECONDS + 1), "-vn", "-ac", "1",
        "-ar", "16000", "-c:a", "pcm_s16le", "-f", "wav", "-y", str(destination),
    ]
    try:
        result = subprocess.run(command, capture_output=True, timeout=60, check=False)
    except subprocess.TimeoutExpired as exc:
        raise InvalidAudio("Audio decoding timed out.") from exc
    if result.returncode and b"matches no streams" in result.stderr:
        raise MissingAudio("The video contains no audio track.")
    if result.returncode or not destination.exists():
        raise InvalidAudio("No readable audio track. Upload a video or audio file with speech.")
    try:
        with wave.open(str(destination), "rb") as audio:
            seconds = audio.getnframes() / audio.getframerate()
    except (wave.Error, EOFError) as exc:
        raise InvalidAudio("Invalid decoded audio.") from exc
    if seconds <= 0 or seconds > MAX_SECONDS:
        raise InvalidAudio("Audio must be between 0 and 60 seconds.")


@lru_cache(maxsize=1)
def whisper_model():
    from faster_whisper import WhisperModel

    # The first call downloads the model into the local Hugging Face cache.
    return WhisperModel("base", device="cpu", compute_type="int8", cpu_threads=4)


def transcribe(audio: Path) -> tuple[str, str]:
    segments, info = whisper_model().transcribe(str(audio), beam_size=3, vad_filter=True)
    # Transcription is lazy. Consume the segments while the temporary WAV exists.
    return " ".join(segment.text.strip() for segment in segments).strip(), info.language
