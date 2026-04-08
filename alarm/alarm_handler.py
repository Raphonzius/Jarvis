"""
Alarm handler — runs when an alarm fires.

Flow:
  1. Announce the alarm (JARVIS wake-up line)
  2. Ask a pain-mode challenge question
  3. Listen for user answer via mic → STT
  4. Wrong answer → escalate volume + sass, loop
  5. Correct answer → dismiss, maybe say good morning summary
"""

import logging
import time
import threading
from datetime import datetime

from core import tts, audio
from core.stt import transcribe_bytes
from core.pain_mode import get_challenge, check_answer
from core.wake_word import WakeWordListener
import config

log = logging.getLogger(__name__)

_alarm_active = False
_alarm_lock = threading.Lock()


def handle_alarm() -> None:
    """
    Entry point called by the scheduler when an alarm fires.
    Runs in the scheduler's thread pool — all blocking I/O is fine here.
    """
    global _alarm_active

    with _alarm_lock:
        if _alarm_active:
            log.warning("Alarm already active — skipping duplicate trigger.")
            return
        _alarm_active = True

    try:
        _run_alarm()
    finally:
        with _alarm_lock:
            _alarm_active = False


def _run_alarm() -> None:
    now = datetime.now().strftime("%H:%M")
    log.info("Running alarm at %s", now)

    # Set volume to default before starting
    audio.set_volume(config.VOLUME_DEFAULT)

    # Wake-up announcement
    tts.speak(
        f"Bom dia, senhor. São exatamente {_format_time(now)}. "
        "O senhor não irá dormir novamente sem antes demonstrar que está acordado."
    )
    time.sleep(0.5)

    challenge = get_challenge(difficulty="medium")
    wrong_count = 0
    current_volume = config.VOLUME_DEFAULT

    while True:
        # Ask the challenge
        _speak_challenge(challenge, wrong_count)

        # Listen for answer (use a temporary wake-word listener for one-shot recording)
        tts.speak("Aguardando resposta...")
        audio_bytes = _listen_for_answer()

        if not audio_bytes:
            log.warning("No audio captured for answer.")
            tts.speak("Não ouvi nada, senhor. Tente novamente.")
            continue

        answer_text = transcribe_bytes(audio_bytes)
        log.info("User answered: %r", answer_text)

        if check_answer(challenge, answer_text):
            _handle_correct(wrong_count)
            break
        else:
            wrong_count += 1
            current_volume = _handle_wrong(wrong_count, current_volume)

            # New challenge every 3 wrong answers to prevent memorisation
            if wrong_count % 3 == 0:
                challenge = get_challenge(difficulty="hard")
                tts.speak("Desafio alterado. Vamos tentar algo mais difícil, senhor.")


def _speak_challenge(challenge: dict, wrong_count: int) -> None:
    if wrong_count == 0:
        prefix = "Responda a seguinte pergunta para desligar o alarme:"
    elif wrong_count < config.PAIN_MAX_WRONG_ANSWERS:
        prefix = config.PAIN_WRONG_RESPONSES[
            min(wrong_count - 1, len(config.PAIN_WRONG_RESPONSES) - 1)
        ]
    else:
        prefix = config.PAIN_INSULT_MODE_LINES[
            (wrong_count - config.PAIN_MAX_WRONG_ANSWERS) % len(config.PAIN_INSULT_MODE_LINES)
        ]

    tts.speak(f"{prefix} {challenge['question']}")


def _handle_wrong(wrong_count: int, current_volume: int) -> int:
    log.info("Wrong answer #%d", wrong_count)
    new_volume = min(
        current_volume + config.VOLUME_STEP_ESCALATION,
        config.VOLUME_MAX
    )
    audio.set_volume(new_volume)
    log.info("Volume escalated to %d%%", new_volume)
    return new_volume


def _handle_correct(wrong_count: int) -> None:
    log.info("Correct answer after %d wrong attempt(s).", wrong_count)
    audio.set_volume(config.VOLUME_DEFAULT)

    if wrong_count == 0:
        tts.speak("Correto, senhor. Bom dia. Que tenha um dia produtivo.")
    elif wrong_count < 3:
        tts.speak(
            f"Correto. Levou {wrong_count} tentativa(s), mas conseguiu. "
            "Nível de confiança: moderado."
        )
    else:
        tts.speak(
            f"Finalmente correto após {wrong_count} tentativas, senhor. "
            "Sugiro que durma mais cedo esta noite."
        )


def _listen_for_answer() -> bytes | None:
    """
    Record one utterance from the mic for pain mode answer.
    Unlike normal flow, we don't need wake word — just record directly.
    """
    import pyaudio
    import webrtcvad

    pa = pyaudio.PyAudio()
    vad = webrtcvad.Vad(config.VAD_AGGRESSIVENESS)

    frame_duration_ms = 30
    frame_size = int(config.SAMPLE_RATE * frame_duration_ms / 1000)
    silence_frames_needed = int(config.VAD_SILENCE_DURATION_MS / frame_duration_ms)

    stream = pa.open(
        rate=config.SAMPLE_RATE,
        channels=config.CHANNELS,
        format=pyaudio.paInt16,
        input=True,
        input_device_index=config.INPUT_DEVICE_INDEX,
        frames_per_buffer=frame_size,
    )

    frames = []
    silent_count = 0
    speech_started = False
    max_frames = int(10_000 / frame_duration_ms)  # 10s cap

    try:
        for _ in range(max_frames):
            raw = stream.read(frame_size, exception_on_overflow=False)
            try:
                is_speech = vad.is_speech(raw, config.SAMPLE_RATE)
            except Exception:
                is_speech = False

            if is_speech:
                speech_started = True
                silent_count = 0
                frames.append(raw)
            elif speech_started:
                frames.append(raw)
                silent_count += 1
                if silent_count >= silence_frames_needed:
                    break
    finally:
        stream.stop_stream()
        stream.close()
        pa.terminate()

    return b"".join(frames) if frames else None


def _format_time(time_str: str) -> str:
    """Convert 'HH:MM' to spoken Portuguese format."""
    h, m = time_str.split(":")
    h, m = int(h), int(m)
    if m == 0:
        return f"{h} horas"
    return f"{h} horas e {m} minutos"
