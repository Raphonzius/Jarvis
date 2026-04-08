"""
Always-on wake word listener using openWakeWord.
Detects "Hey Jarvis", then records until silence (webrtcvad),
returns the audio bytes for STT.

Usage:
    from core.wake_word import WakeWordListener
    listener = WakeWordListener()
    listener.start(callback=on_wake)   # non-blocking

    def on_wake(audio_bytes: bytes):
        text = transcribe_bytes(audio_bytes)
        ...
"""

import logging
import threading
from collections.abc import Callable

import numpy as np
import webrtcvad
import openwakeword
from openwakeword.model import Model

import config

log = logging.getLogger(__name__)


class WakeWordListener:
    """
    Runs in a background thread.
    Listens for "Hey Jarvis" → records utterance → calls callback(audio_bytes).
    """

    def __init__(self) -> None:
        import pyaudio  # lazy: fails clearly at instantiation, not import

        openwakeword.utils.download_models()  # no-op if already downloaded
        self._model = Model(
            wakeword_models=["hey_jarvis"],
            inference_framework="tflite",
        )
        self._vad = webrtcvad.Vad(config.VAD_AGGRESSIVENESS)
        self._pa = pyaudio.PyAudio()
        self._pyaudio = pyaudio
        self._running = False
        self._thread: threading.Thread | None = None
        self._callback: Callable[[bytes], None] | None = None

    def start(self, callback: Callable[[bytes], None]) -> None:
        """Start listening in a background daemon thread."""
        self._callback = callback
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        log.info("Wake word listener started — say 'Hey Jarvis'")

    def stop(self) -> None:
        """Signal the listener thread to stop."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=3)

    def _run(self) -> None:
        stream = self._pa.open(
            rate=config.SAMPLE_RATE,
            channels=config.CHANNELS,
            format=self._pyaudio.paInt16,
            input=True,
            input_device_index=config.INPUT_DEVICE_INDEX,
            frames_per_buffer=config.WAKE_WORD_CHUNK_SIZE,
        )

        log.debug("Mic stream opened — waiting for wake word...")

        try:
            while self._running:
                chunk = stream.read(
                    config.WAKE_WORD_CHUNK_SIZE, exception_on_overflow=False
                )
                audio_np = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32768.0

                scores = self._model.predict(audio_np)
                score = scores.get("hey_jarvis", 0.0)

                if score >= config.WAKE_WORD_THRESHOLD:
                    log.info("Wake word detected (score=%.2f) — recording...", score)
                    audio_bytes = self._record_utterance(stream)
                    if audio_bytes and self._callback:
                        self._callback(audio_bytes)
                    # Reset model state to avoid double-triggers
                    self._model.reset()

        finally:
            stream.stop_stream()
            stream.close()

    def _record_utterance(self, stream) -> bytes:
        """
        Record audio until silence is detected via VAD.
        Returns raw PCM bytes (int16, 16kHz, mono).
        """
        # VAD operates on 10/20/30ms frames at 16kHz
        frame_duration_ms = 30
        frame_size = int(config.SAMPLE_RATE * frame_duration_ms / 1000)  # 480 samples

        silence_frames_needed = int(
            config.VAD_SILENCE_DURATION_MS / frame_duration_ms
        )

        frames: list[bytes] = []
        silent_count = 0
        max_record_frames = int(15_000 / frame_duration_ms)  # 15s hard cap

        # Drain the chunk buffer with slightly larger reads for VAD frames
        for _ in range(max_record_frames):
            if not self._running:
                break

            raw = stream.read(frame_size, exception_on_overflow=False)
            frames.append(raw)

            try:
                is_speech = self._vad.is_speech(raw, config.SAMPLE_RATE)
            except Exception:
                is_speech = True  # if VAD errors, assume speech

            if is_speech:
                silent_count = 0
            else:
                silent_count += 1

            if silent_count >= silence_frames_needed and len(frames) > 5:
                log.debug("Silence detected — stopping recording (%d frames)", len(frames))
                break

        return b"".join(frames)
