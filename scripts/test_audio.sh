#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# JARVIS — Audio pipeline sanity check
# Tests mic input, TTS output, and full roundtrip before running main.py
# ─────────────────────────────────────────────────────────────────────────────

set -euo pipefail

JARVIS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$JARVIS_DIR/venv/bin/activate"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  JARVIS Audio Test"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# ── Test 1: List audio devices ────────────────────────────────────────────────
echo ""
echo "[1] Audio devices (ALSA):"
aplay -l 2>/dev/null | grep "^card" || echo "  (none found)"
echo ""
echo "Capture devices:"
arecord -l 2>/dev/null | grep "^card" || echo "  (none found)"

# ── Test 2: TTS output ────────────────────────────────────────────────────────
echo ""
echo "[2] Testing Piper TTS → Bose speaker..."
PIPER_BIN="$JARVIS_DIR/bin/piper/piper"
PIPER_MODEL="$JARVIS_DIR/models/piper/pt_BR-faber-medium.onnx"
TMP_WAV="/tmp/jarvis_test_tts.wav"

if [ ! -f "$PIPER_BIN" ]; then
    echo "  ✗ Piper not found. Run setup_pi.sh first."
    exit 1
fi

echo "Sistema JARVIS iniciando testes de áudio." | \
    "$PIPER_BIN" --model "$PIPER_MODEL" --output_file "$TMP_WAV"
aplay "$TMP_WAV"
rm -f "$TMP_WAV"
echo "  ✓ TTS OK — you should have heard JARVIS speak."

# ── Test 3: Mic recording ─────────────────────────────────────────────────────
echo ""
echo "[3] Recording 3 seconds from mic (Fifine K053)..."
echo "    Speak something now..."
TMP_REC="/tmp/jarvis_test_rec.wav"
arecord -f S16_LE -r 16000 -c 1 -d 3 "$TMP_REC"
echo "  Playing back what was recorded..."
aplay "$TMP_REC"
rm -f "$TMP_REC"
echo "  ✓ Mic OK — you should have heard your own voice."

# ── Test 4: whisper.cpp ───────────────────────────────────────────────────────
echo ""
echo "[4] Testing whisper.cpp STT..."
WHISPER_BIN="$JARVIS_DIR/bin/whisper-cpp/main"
WHISPER_MODEL="$JARVIS_DIR/models/whisper/ggml-base.bin"
TMP_STT="/tmp/jarvis_test_stt.wav"

if [ ! -f "$WHISPER_BIN" ]; then
    echo "  ✗ whisper.cpp not found. Run setup_pi.sh first."
    exit 1
fi

echo "    Recording 4 seconds — say something in Portuguese..."
arecord -f S16_LE -r 16000 -c 1 -d 4 "$TMP_STT"
echo "    Transcribing..."
RESULT=$("$WHISPER_BIN" -m "$WHISPER_MODEL" -f "$TMP_STT" --language pt --no-timestamps 2>/dev/null | tail -1)
rm -f "$TMP_STT"
echo "  Transcription: $RESULT"
echo "  ✓ STT OK"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  All tests passed. Ready to run:"
echo "  source venv/bin/activate && python main.py"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
