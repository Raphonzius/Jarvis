"""
Audio I/O helpers.
- play()       : plays a WAV file via aplay to the configured ALSA device
- set_volume() : adjusts master volume via amixer
- record()     : records from the USB mic for a fixed duration (used for testing)

All heavy lifting (wake word recording, VAD) lives in wake_word.py.
"""

import subprocess
import logging
from pathlib import Path

import config

log = logging.getLogger(__name__)


def play(wav_path: str | Path) -> None:
    """Play a WAV file through the Bose speaker (ALSA AUX out)."""
    cmd = [
        "aplay",
        "-D", config.OUTPUT_ALSA_DEVICE,
        str(wav_path),
    ]
    log.debug("Playing: %s", wav_path)
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        log.error("aplay error: %s", result.stderr.decode())


def set_volume(percent: int) -> None:
    """Set master volume (0–100) via amixer."""
    percent = max(0, min(100, percent))
    cmd = ["amixer", "sset", "Master", f"{percent}%"]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        log.warning("amixer error: %s", result.stderr.decode())
    else:
        log.debug("Volume set to %d%%", percent)


def record(duration_sec: float, output_path: str | Path) -> None:
    """
    Record from the USB mic for a fixed duration.
    Used by test_audio.sh and integration tests — not the main listen loop.
    """
    cmd = [
        "arecord",
        "-D", f"hw:{config.INPUT_DEVICE_INDEX or 0},0",
        "-f", "S16_LE",
        "-r", str(config.SAMPLE_RATE),
        "-c", str(config.CHANNELS),
        "-d", str(int(duration_sec)),
        str(output_path),
    ]
    log.info("Recording %.1fs to %s", duration_sec, output_path)
    subprocess.run(cmd, check=True)
