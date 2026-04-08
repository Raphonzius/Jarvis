"""
NVIDIA NIM LLM client — OpenAI-compatible API (streaming).
Model: abacusai/dracarys-llama-3.1-70b-instruct

Features:
- Streaming via stream=True (matches NIM's recommended usage)
- Sentence-boundary streaming: yields complete sentences as they arrive
  so TTS can start speaking before the full response is done
- JARVIS personality in pt-BR
- Rolling conversation memory (last N turns)
- Idle timeout clears memory
- Detects alarm intent ("ALARM HH:MM") in responses

Usage:
    # Full response (blocking)
    from core.llm import chat
    text, alarm = chat("Que horas são?")

    # Streaming sentences (non-blocking, for lower latency TTS)
    from core.llm import stream_chat
    for sentence, alarm in stream_chat("Me acorde às 7:30"):
        speak(sentence)   # TTS fires per sentence, not after full response
"""

import re
import time
import logging
import threading
from collections.abc import Generator
from openai import OpenAI

import config

log = logging.getLogger(__name__)

_client = OpenAI(
    api_key=config.NIM_API_KEY,
    base_url=config.NIM_BASE_URL,
)

# Conversation memory — list of {"role": ..., "content": ...}
_history: list[dict] = []
_last_message_time: float = 0.0
_history_lock = threading.Lock()

_ALARM_PATTERN    = re.compile(r"ALARM\s+(\d{1,2}:\d{2})")
_SENTENCE_ENDINGS = re.compile(r"(?<=[.!?])\s+")   # split on sentence boundaries


def chat(user_message: str) -> tuple[str, str | None]:
    """
    Blocking chat — collects the full streamed response, returns it.

    Returns:
        (response_text, alarm_time | None)
    """
    sentences = list(stream_chat(user_message))
    full_text  = " ".join(s for s, _ in sentences).strip()
    alarm_time = next((a for _, a in sentences if a), None)
    return full_text, alarm_time


def stream_chat(
    user_message: str,
) -> Generator[tuple[str, str | None], None, None]:
    """
    Streaming chat — yields (sentence, alarm_time) tuples as sentences complete.
    alarm_time is only non-None on the chunk where the ALARM tag was found.

    Designed to feed directly into TTS so speech starts before generation ends:

        for sentence, alarm in stream_chat(user_text):
            speak(sentence)          # fires immediately per sentence
            if alarm: schedule(alarm)
    """
    global _last_message_time

    with _history_lock:
        _maybe_clear_memory()
        _history.append({"role": "user", "content": user_message})
        _last_message_time = time.time()
        if len(_history) > config.CONVERSATION_MEMORY_TURNS * 2:
            _history[:] = _history[-(config.CONVERSATION_MEMORY_TURNS * 2):]
        messages = [{"role": "system", "content": config.SYSTEM_PROMPT}] + list(_history)

    log.debug("Streaming NIM: %r", user_message[:80])

    stream = _client.chat.completions.create(
        model=config.NIM_MODEL,
        messages=messages,
        temperature=config.LLM_TEMPERATURE,
        max_tokens=config.LLM_MAX_TOKENS,
        stream=True,
    )

    buffer    = ""
    full_resp = ""

    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta is None:
            continue

        buffer    += delta
        full_resp += delta

        # Yield complete sentences as they accumulate
        parts = _SENTENCE_ENDINGS.split(buffer)
        # Last part may be incomplete — keep it in buffer
        for sentence in parts[:-1]:
            sentence = sentence.strip()
            if not sentence:
                continue

            alarm_time = _extract_alarm(sentence)
            clean      = _ALARM_PATTERN.sub("", sentence).strip()

            if clean:
                log.info("JARVIS (stream): %r | alarm=%s", clean[:80], alarm_time)
                yield clean, alarm_time

        buffer = parts[-1]  # remainder (incomplete sentence)

    # Yield anything left in buffer after stream ends
    if buffer.strip():
        alarm_time = _extract_alarm(buffer)
        clean      = _ALARM_PATTERN.sub("", buffer).strip()
        if clean:
            log.info("JARVIS (final): %r | alarm=%s", clean[:80], alarm_time)
            yield clean, alarm_time

    # Save full response to memory
    with _history_lock:
        _history.append({"role": "assistant", "content": full_resp.strip()})


def clear_memory() -> None:
    """Manually clear conversation history."""
    with _history_lock:
        _history.clear()
    log.debug("Conversation memory cleared.")


def _extract_alarm(text: str) -> str | None:
    match = _ALARM_PATTERN.search(text)
    return match.group(1) if match else None


def _maybe_clear_memory() -> None:
    """Clear memory if the user has been idle too long."""
    global _history, _last_message_time
    if (
        _history
        and time.time() - _last_message_time > config.CONVERSATION_TIMEOUT_SEC
    ):
        log.info("Idle timeout — clearing conversation memory.")
        _history = []
