"""
Windows dev test: mic -> STT -> LLM -> TTS -> speakers

  IN:  Grupo de microfones (Intel Smart Sound)
  OUT: Alto-falantes (Realtek Audio)

STT priority (first available):
  1. SpeechRecognition + Google free API  (already installed)
  2. OpenAI Whisper API                   (add OPENAI_API_KEY to .env)
  3. Typed input fallback                 (no setup needed)
LLM:  NVIDIA NIM  (NIM_API_KEY in .env)
TTS:  Windows SAPI -> WAV -> sounddevice (Realtek device)

Run:
    python scripts/test_pipeline_windows.py
"""

import os
import sys
import wave
import tempfile
import subprocess
from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf
from dotenv import load_dotenv

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from core.llm import chat

SAMPLE_RATE    = 16000
CHANNELS       = 1
RECORD_SECONDS = 5

IN_NAME_HINT   = "microfones"  # Intel Smart Sound mic
OUT_NAME_HINT  = "realtek"     # Realtek speakers


# ── Device discovery ──────────────────────────────────────────────────────────

def list_devices() -> None:
    print("\n  Available devices:")
    for d in sd.query_devices():
        ins  = d["max_input_channels"]
        outs = d["max_output_channels"]
        tag  = "/".join(filter(None, ["IN" if ins > 0 else "", "OUT" if outs > 0 else ""]))
        print(f"    [{d['index']}] {d['name']} ({tag})")


def find_device(hint: str, kind: str) -> int:
    for d in sd.query_devices():
        if hint.lower() not in d["name"].lower():
            continue
        if kind == "input"  and d["max_input_channels"] > 0:
            return d["index"]
        if kind == "output" and d["max_output_channels"] > 0:
            return d["index"]
    return None


# ── Audio I/O ─────────────────────────────────────────────────────────────────

def record(device: int, path: str) -> None:
    print(f"  [mic] Recording {RECORD_SECONDS}s... speak now.")
    audio = sd.rec(
        int(RECORD_SECONDS * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype="int16",
        device=device,
    )
    sd.wait()
    sf.write(path, audio, SAMPLE_RATE, subtype="PCM_16")


def play_wav(device: int, path: str) -> None:
    data, rate = sf.read(path, dtype="int16")
    sd.play(data, rate, device=device)
    sd.wait()


# ── STT ───────────────────────────────────────────────────────────────────────

def transcribe(wav_path: str) -> str:
    # Option 1: SpeechRecognition + Google (no key)
    try:
        import speech_recognition as sr
        r = sr.Recognizer()
        with sr.AudioFile(wav_path) as source:
            audio = r.record(source)
        text = r.recognize_google(audio, language="pt-BR")
        print("  [stt] via Google (SpeechRecognition)")
        return text.strip()
    except ImportError:
        pass
    except Exception as e:
        print(f"  [stt] Google STT failed: {e}")

    # Option 2: OpenAI Whisper API
    api_key = os.getenv("OPENAI_API_KEY", "")
    if api_key:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        with open(wav_path, "rb") as f:
            result = client.audio.transcriptions.create(
                model="whisper-1", file=f, language="pt"
            )
        print("  [stt] via OpenAI Whisper API")
        return result.text.strip()

    # Option 3: typed input
    print("  [stt] No STT available. Install SpeechRecognition or add OPENAI_API_KEY.")
    return input("  [stt] Type what you said: ").strip()


# ── TTS ───────────────────────────────────────────────────────────────────────

def synthesize_wav(text: str, out_path: str) -> None:
    """Windows SAPI -> WAV (no extra packages)."""
    safe = text.replace("'", "''").replace('"', '`"')
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.SetOutputToWaveFile('{out_path}'); "
        f"$s.Speak('{safe}'); "
        "$s.SetOutputToDefaultAudioDevice()"
    )
    subprocess.run(["powershell", "-Command", script], check=True, capture_output=True)


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("\n=== JARVIS Windows Pipeline Test ===\n")

    in_idx  = find_device(IN_NAME_HINT, "input")
    out_idx = find_device(OUT_NAME_HINT, "output")

    if in_idx is None:
        print(f"  ERROR: mic '{IN_NAME_HINT}' not found.")
        list_devices()
        sys.exit(1)

    if out_idx is None:
        print(f"  ERROR: speaker '{OUT_NAME_HINT}' not found.")
        list_devices()
        sys.exit(1)

    print(f"  IN  [{in_idx}] {sd.query_devices(in_idx)['name']}")
    print(f"  OUT [{out_idx}] {sd.query_devices(out_idx)['name']}\n")

    with tempfile.TemporaryDirectory() as tmp:
        rec_path = os.path.join(tmp, "recording.wav")
        tts_path = os.path.join(tmp, "response.wav")

        # 1. Record
        record(in_idx, rec_path)

        # 2. STT
        print("  [stt] Transcribing...")
        text = transcribe(rec_path)
        print(f"  [stt] You said: {text!r}")

        if not text:
            print("  [stt] Nothing captured — aborting.")
            return

        # 3. LLM
        print("  [llm] Sending to NIM...")
        response, alarm = chat(text)
        print(f"  [llm] JARVIS: {response!r}")
        if alarm:
            print(f"  [llm] Alarm: {alarm}")

        # 4. TTS
        print("  [tts] Synthesizing...")
        synthesize_wav(response, tts_path)

        # 5. Play
        print("  [out] Playing on Realtek...")
        play_wav(out_idx, tts_path)

    print("\nPipeline OK.")


if __name__ == "__main__":
    main()
