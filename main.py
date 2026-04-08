"""
JARVIS — Entry point.

Starts:
  1. Alarm scheduler (APScheduler + SQLite, persists across restarts)
  2. Wake word listener (background thread, always-on)

Main loop:
  Hey Jarvis → record → STT → LLM → TTS → play
  If LLM detects alarm intent → schedule it
"""

import logging
import signal
import sys
import threading
import time

import config
from core.tts import speak
from core.stt import transcribe_bytes
from core.llm import stream_chat
from core.audio import set_volume
from core.wake_word import WakeWordListener
from alarm.scheduler import AlarmScheduler
from alarm.alarm_handler import handle_alarm

# ── Logging ───────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("jarvis")

# ── Globals ───────────────────────────────────────────────────────────────────

_scheduler: AlarmScheduler | None = None
_listener: WakeWordListener | None = None
_busy_lock = threading.Lock()  # atomic: prevent overlapping wake word triggers


# ── Wake word callback ────────────────────────────────────────────────────────

def on_wake(audio_bytes: bytes) -> None:
    """Called by WakeWordListener when 'Hey Jarvis' is detected."""
    if not _busy_lock.acquire(blocking=False):
        log.debug("Still processing previous request — ignoring wake.")
        return
    try:
        _process(audio_bytes)
    except Exception as e:
        log.exception("Error in pipeline: %s", e)
        speak("Desculpe, senhor. Ocorreu um erro interno.")
    finally:
        _busy_lock.release()


def _process(audio_bytes: bytes) -> None:
    # 1. STT
    log.info("Transcribing...")
    user_text = transcribe_bytes(audio_bytes).strip()

    if not user_text:
        log.warning("Empty transcription — ignoring.")
        return

    log.info("USER: %s", user_text)

    # 2. LLM (streaming) → TTS fires per sentence, not after full response
    for sentence, alarm_time in stream_chat(user_text):
        speak(sentence)

        # 3. Schedule alarm if detected in this chunk
        if alarm_time and _scheduler:
            try:
                _scheduler.set_alarm(alarm_time)
                log.info("Alarm scheduled for %s", alarm_time)
            except ValueError as e:
                log.error("Failed to schedule alarm: %s", e)


# ── Startup ───────────────────────────────────────────────────────────────────

def main() -> None:
    global _scheduler, _listener

    log.info("Initialising JARVIS...")

    # Validate required binaries exist
    _check_requirements()

    # Set default volume
    set_volume(config.VOLUME_DEFAULT)

    # Start alarm scheduler
    _scheduler = AlarmScheduler(on_alarm=handle_alarm)
    _scheduler.start()

    scheduled = _scheduler.list_alarms()
    if scheduled:
        log.info("Active alarms: %s", ", ".join(scheduled))

    # Start wake word listener
    _listener = WakeWordListener()
    _listener.start(callback=on_wake)

    # Boot announcement
    speak("Sistema JARVIS online. Pronto para servir, senhor.")

    # Graceful shutdown on SIGINT / SIGTERM
    def _shutdown(sig, frame):
        log.info("Shutting down JARVIS...")
        speak("Encerrando sistemas. Até logo, senhor.")
        _listener.stop()
        _scheduler.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    log.info("JARVIS ready. Listening for 'Hey Jarvis'...")

    # Keep main thread alive
    while True:
        time.sleep(1)


def _check_requirements() -> None:
    """Fail fast with clear messages if binaries/models are missing.

    Set JARVIS_DEV=1 in .env to skip binary checks (Windows dev mode).
    """
    import os
    if os.getenv("JARVIS_DEV") == "1":
        log.warning("JARVIS_DEV=1 — skipping binary checks (dev mode).")
        return

    missing = []

    if not config.WHISPER_BIN.exists():
        missing.append(f"whisper.cpp binary: {config.WHISPER_BIN}")
    if not config.WHISPER_MODEL.exists():
        missing.append(f"Whisper model: {config.WHISPER_MODEL}")
    if not config.PIPER_BIN.exists():
        missing.append(f"Piper binary: {config.PIPER_BIN}")
    if not config.PIPER_MODEL.exists():
        missing.append(f"Piper model: {config.PIPER_MODEL}")
    if not config.NIM_API_KEY:
        missing.append("NIM_API_KEY not set in .env")

    if missing:
        log.error("Missing required components:")
        for m in missing:
            log.error("  - %s", m)
        log.error("Run: bash scripts/setup_pi.sh")
        sys.exit(1)


if __name__ == "__main__":
    main()
