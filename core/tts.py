"""
Text-to-Speech via Piper (local C++ binary).
Voice: pt_BR-faber-medium

Usage:
    from core.tts import speak
    speak("Bom dia, senhor.")
"""

import subprocess
import tempfile
import logging
from pathlib import Path

import config
from core.audio import play

log = logging.getLogger(__name__)


def speak(text: str) -> None:
    """
    Generate speech from text using Piper and play it immediately.
    Blocks until audio finishes playing.
    """
    wav_path = _synthesize(text)
    play(wav_path)
    wav_path.unlink(missing_ok=True)


def synthesize_to_file(text: str, output_path: str | Path) -> Path:
    """
    Generate speech and save to a specific path without playing.
    Returns the output path.
    """
    return _synthesize(text, output_path=Path(output_path))


def _synthesize(text: str, output_path: Path | None = None) -> Path:
    """
    Internal: run piper binary, return path to generated WAV.
    If output_path is None, writes to a temp file (caller must delete).
    """
    if not config.PIPER_BIN.exists():
        raise FileNotFoundError(
            f"Piper binary not found at {config.PIPER_BIN}. "
            "Run scripts/setup_pi.sh to install."
        )
    if not config.PIPER_MODEL.exists():
        raise FileNotFoundError(
            f"Piper model not found at {config.PIPER_MODEL}. "
            "Run scripts/setup_pi.sh to download."
        )

    if output_path is None:
        tmp = tempfile.NamedTemporaryFile(
            suffix=".wav", dir=config.TMP_DIR, delete=False
        )
        output_path = Path(tmp.name)
        tmp.close()

    cmd = [
        str(config.PIPER_BIN),
        "--model", str(config.PIPER_MODEL),
        "--output_file", str(output_path),
    ]

    log.debug("Piper TTS: %r → %s", text[:60], output_path)

    result = subprocess.run(
        cmd,
        input=text.encode("utf-8"),
        capture_output=True,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Piper failed (exit {result.returncode}): "
            f"{result.stderr.decode()}"
        )

    return output_path
