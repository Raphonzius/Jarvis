"""
Windows mic + speaker test using PyAudio.
Runs 3 steps:
  1. List audio devices
  2. Record 3s from mic
  3. Play back the recording
"""

import wave
import tempfile
import os
import pyaudio

SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK = 1024
FORMAT = pyaudio.paInt16
RECORD_SECONDS = 3


def list_devices(pa: pyaudio.PyAudio) -> None:
    print("\n[1] Audio devices:")
    for i in range(pa.get_device_count()):
        info = pa.get_device_info_by_index(i)
        tag = []
        if info["maxInputChannels"] > 0:
            tag.append("IN")
        if info["maxOutputChannels"] > 0:
            tag.append("OUT")
        print(f"  [{i}] {info['name']} ({'/'.join(tag)})")


def record(pa: pyaudio.PyAudio, path: str) -> None:
    print(f"\n[2] Recording {RECORD_SECONDS}s — speak now...")
    stream = pa.open(
        format=FORMAT,
        channels=CHANNELS,
        rate=SAMPLE_RATE,
        input=True,
        frames_per_buffer=CHUNK,
    )
    frames = []
    for _ in range(int(SAMPLE_RATE / CHUNK * RECORD_SECONDS)):
        frames.append(stream.read(CHUNK))
    stream.stop_stream()
    stream.close()

    with wave.open(path, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(pa.get_sample_size(FORMAT))
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b"".join(frames))
    print(f"  Saved to {path}")


def playback(pa: pyaudio.PyAudio, path: str) -> None:
    print("\n[3] Playing back recording...")
    with wave.open(path, "rb") as wf:
        stream = pa.open(
            format=pa.get_format_from_width(wf.getsampwidth()),
            channels=wf.getnchannels(),
            rate=wf.getframerate(),
            output=True,
        )
        data = wf.readframes(CHUNK)
        while data:
            stream.write(data)
            data = wf.readframes(CHUNK)
        stream.stop_stream()
        stream.close()
    print("  Done.")


def main() -> None:
    pa = pyaudio.PyAudio()
    try:
        list_devices(pa)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            tmp = f.name
        try:
            record(pa, tmp)
            playback(pa, tmp)
        finally:
            os.unlink(tmp)
    finally:
        pa.terminate()
    print("\nAudio test OK.")


if __name__ == "__main__":
    main()
