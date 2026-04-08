"""
Speech-to-Text via whisper.cpp (local C++ binary).
Model: ggml-base.bin (multilingual — handles pt-BR natively)

Usage:
    from core.stt import transcribe
    text = transcribe(wav_path)
"""

import subprocess
import tempfile
import logging
from pathlib import Path

import config

log = logging.getLogger(__name__)


def transcribe(wav_path: str | Path) -> str:
    """
    Transcribe a WAV file using whisper.cpp.
    Returns the transcribed text (stripped, no newlines).
    """
    wav_path = Path(wav_path)

    if not config.WHISPER_BIN.exists():
        raise FileNotFoundError(
            f"whisper.cpp binary not found at {config.WHISPER_BIN}. "
            "Run scripts/setup_pi.sh to build."
        )
    if not config.WHISPER_MODEL.exists():
        raise FileNotFoundError(
            f"Whisper model not found at {config.WHISPER_MODEL}. "
            "Run scripts/setup_pi.sh to download."
        )

    cmd = [
        str(config.WHISPER_BIN),
        "-m", str(config.WHISPER_MODEL),
        "-f", str(wav_path),
        "--language", "pt",     # Brazilian Portuguese
        "--output-txt",         # write result to <wav>.txt
        "--no-timestamps",      # clean output, no [00:00.00] prefixes
        "-t", "4",              # threads (Pi 4 has 4 cores)
    ]

    log.debug("Transcribing: %s", wav_path)
    result = subprocess.run(cmd, capture_output=True)

    if result.returncode != 0:
        log.error("whisper.cpp error: %s", result.stderr.decode())
        return ""

    # whisper.cpp --output-txt writes to <wav_path>.txt
    txt_path = wav_path.with_suffix(".txt")
    if txt_path.exists():
        text = txt_path.read_text(encoding="utf-8").strip()
        txt_path.unlink()
        log.debug("Transcription: %r", text)
        return text

    # Fallback: parse stdout
    stdout = result.stdout.decode("utf-8", errors="replace").strip()
    return stdout


def transcribe_bytes(audio_bytes: bytes) -> str:
    """
    Transcribe raw PCM bytes (int16, 16kHz, mono).
    Saves to a temp WAV file, transcribes, cleans up.
    """
    import wave

    tmp = tempfile.NamedTemporaryFile(
        suffix=".wav", dir=config.TMP_DIR, delete=False
    )
    tmp_path = Path(tmp.name)
    tmp.close()

    with wave.open(str(tmp_path), "wb") as wf:
        wf.setnchannels(config.CHANNELS)
        wf.setsampwidth(config.SAMPLE_WIDTH)
        wf.setframerate(config.SAMPLE_RATE)
        wf.writeframes(audio_bytes)

    try:
        return transcribe(tmp_path)
    finally:
        tmp_path.unlink(missing_ok=True)
