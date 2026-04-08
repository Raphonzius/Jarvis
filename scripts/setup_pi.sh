#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# JARVIS — One-shot Raspberry Pi setup
# Run once as the user (not root). Will sudo where needed.
#
# What this does:
#   1. System deps (git, cmake, ffmpeg, alsa, python3-venv, etc.)
#   2. Builds whisper.cpp from source
#   3. Downloads ggml-base.bin (multilingual Whisper model)
#   4. Downloads Piper binary + pt_BR-faber-medium voice model
#   5. Creates Python venv and installs requirements.txt
#   6. Installs systemd service
# ─────────────────────────────────────────────────────────────────────────────

set -euo pipefail

JARVIS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN_DIR="$JARVIS_DIR/bin"
MODELS_DIR="$JARVIS_DIR/models"
VENV="$JARVIS_DIR/venv"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  JARVIS Setup — Raspberry Pi"
echo "  Dir: $JARVIS_DIR"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# ── 1. System dependencies ────────────────────────────────────────────────────
echo ""
echo "[1/5] Installing system packages..."
sudo apt-get update -qq
sudo apt-get install -y \
    git cmake build-essential \
    python3 python3-venv python3-pip \
    ffmpeg \
    alsa-utils portaudio19-dev \
    wget curl

# ── 2. Build whisper.cpp ──────────────────────────────────────────────────────
echo ""
echo "[2/5] Building whisper.cpp..."
mkdir -p "$BIN_DIR"

if [ ! -f "$BIN_DIR/whisper-cpp/main" ]; then
    cd "$BIN_DIR"
    git clone --depth 1 https://github.com/ggerganov/whisper.cpp whisper-cpp
    cd whisper-cpp
    cmake -B build -DWHISPER_BUILD_EXAMPLES=ON
    cmake --build build --config Release -j$(nproc)
    cp build/bin/main "$BIN_DIR/whisper-cpp/main"
    echo "  whisper.cpp built ✓"
else
    echo "  whisper.cpp already built — skipping."
fi

# ── 3. Download Whisper model ─────────────────────────────────────────────────
echo ""
echo "[3/5] Downloading Whisper model (ggml-base, multilingual ~142MB)..."
mkdir -p "$MODELS_DIR/whisper"
MODEL_PATH="$MODELS_DIR/whisper/ggml-base.bin"

if [ ! -f "$MODEL_PATH" ]; then
    cd "$BIN_DIR/whisper-cpp"
    bash models/download-ggml-model.sh base
    cp "models/ggml-base.bin" "$MODEL_PATH"
    echo "  Whisper model downloaded ✓"
else
    echo "  Whisper model already present — skipping."
fi

# ── 4. Download Piper TTS ─────────────────────────────────────────────────────
echo ""
echo "[4/5] Downloading Piper TTS binary + pt_BR-faber-medium voice..."
PIPER_DIR="$BIN_DIR/piper"
mkdir -p "$PIPER_DIR" "$MODELS_DIR/piper"

# Detect architecture
ARCH=$(uname -m)
if [ "$ARCH" = "aarch64" ]; then
    PIPER_RELEASE="piper_linux_aarch64.tar.gz"
elif [ "$ARCH" = "armv7l" ]; then
    PIPER_RELEASE="piper_linux_armv7l.tar.gz"
else
    PIPER_RELEASE="piper_linux_x86_64.tar.gz"
fi

PIPER_URL="https://github.com/rhasspy/piper/releases/latest/download/$PIPER_RELEASE"

if [ ! -f "$PIPER_DIR/piper" ]; then
    wget -q --show-progress -O /tmp/piper.tar.gz "$PIPER_URL"
    tar -xzf /tmp/piper.tar.gz -C "$PIPER_DIR" --strip-components=1
    chmod +x "$PIPER_DIR/piper"
    rm /tmp/piper.tar.gz
    echo "  Piper binary downloaded ✓"
else
    echo "  Piper binary already present — skipping."
fi

# Download pt_BR-faber-medium voice model
VOICE_URL="https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/faber/medium/pt_BR-faber-medium.onnx"
VOICE_JSON_URL="https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/faber/medium/pt_BR-faber-medium.onnx.json"
VOICE_PATH="$MODELS_DIR/piper/pt_BR-faber-medium.onnx"
VOICE_JSON_PATH="$MODELS_DIR/piper/pt_BR-faber-medium.onnx.json"

if [ ! -f "$VOICE_PATH" ]; then
    wget -q --show-progress -O "$VOICE_PATH" "$VOICE_URL"
    wget -q --show-progress -O "$VOICE_JSON_PATH" "$VOICE_JSON_URL"
    echo "  Voice model downloaded ✓"
else
    echo "  Voice model already present — skipping."
fi

# ── 5. Python virtual environment ─────────────────────────────────────────────
echo ""
echo "[5/5] Setting up Python environment..."
cd "$JARVIS_DIR"

if [ ! -d "$VENV" ]; then
    python3 -m venv "$VENV"
fi

source "$VENV/bin/activate"
pip install --upgrade pip -q
pip install -r requirements.txt -q
echo "  Python venv ready ✓"

# Copy .env if not present
if [ ! -f "$JARVIS_DIR/.env" ]; then
    cp "$JARVIS_DIR/.env.example" "$JARVIS_DIR/.env"
    echo ""
    echo "  ⚠  Created .env — add your NIM_API_KEY before starting JARVIS."
fi

# ── Install systemd service ───────────────────────────────────────────────────
SERVICE_SRC="$JARVIS_DIR/service/jarvis.service"
SERVICE_DST="/etc/systemd/system/jarvis.service"

if [ -f "$SERVICE_SRC" ]; then
    # Patch the service file with actual paths
    sed \
        -e "s|__JARVIS_DIR__|$JARVIS_DIR|g" \
        -e "s|__USER__|$USER|g" \
        "$SERVICE_SRC" | sudo tee "$SERVICE_DST" > /dev/null
    sudo systemctl daemon-reload
    echo ""
    echo "  systemd service installed."
    echo "  To enable auto-start: sudo systemctl enable jarvis"
    echo "  To start now:         sudo systemctl start jarvis"
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Setup complete!"
echo ""
echo "  Next steps:"
echo "  1. Edit .env and set NIM_API_KEY"
echo "  2. Run: bash scripts/test_audio.sh"
echo "  3. Run: source venv/bin/activate && python main.py"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
