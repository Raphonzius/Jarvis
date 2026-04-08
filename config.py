"""
Central configuration for JARVIS.
All paths, model names, and tunable parameters live here.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Paths ────────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).parent

# whisper.cpp — compiled binary + model
WHISPER_BIN     = BASE_DIR / "bin" / "whisper-cpp" / "main"
WHISPER_MODEL   = BASE_DIR / "models" / "whisper" / "ggml-base.bin"   # multilingual (handles pt-BR)

# Piper TTS — binary + voice model
PIPER_BIN       = BASE_DIR / "bin" / "piper" / "piper"
PIPER_MODEL     = BASE_DIR / "models" / "piper" / "pt_BR-faber-medium.onnx"

# SQLite for alarm persistence
DB_PATH         = BASE_DIR / "data" / "jarvis.db"

# Challenges bank
CHALLENGES_PATH = BASE_DIR / "data" / "challenges.json"

# Temp audio files (auto-cleaned)
TMP_DIR         = BASE_DIR / "tmp"
TMP_DIR.mkdir(exist_ok=True)

# ── NVIDIA NIM ────────────────────────────────────────────────────────────────

NIM_API_KEY     = os.getenv("NIM_API_KEY", "")
NIM_BASE_URL    = "https://integrate.api.nvidia.com/v1"
NIM_MODEL       = "abacusai/dracarys-llama-3.1-70b-instruct"

# ── Wake Word ─────────────────────────────────────────────────────────────────

WAKE_WORD               = "hey_jarvis"          # openWakeWord built-in model name
WAKE_WORD_THRESHOLD     = 0.5                   # detection confidence (0–1)
WAKE_WORD_CHUNK_SIZE    = 1280                  # samples per chunk (80ms @ 16kHz)

# ── Audio ─────────────────────────────────────────────────────────────────────

SAMPLE_RATE             = 16000                 # Hz — required by openWakeWord + whisper
CHANNELS                = 1
SAMPLE_WIDTH            = 2                     # bytes (int16)
INPUT_DEVICE_INDEX      = (
    int(os.getenv("AUDIO_INPUT_DEVICE_INDEX"))
    if os.getenv("AUDIO_INPUT_DEVICE_INDEX")
    else None
)
OUTPUT_ALSA_DEVICE      = os.getenv("AUDIO_OUTPUT_DEVICE", "default")

# VAD (silence detection after wake word)
VAD_AGGRESSIVENESS      = 2                     # 0–3, higher = more aggressive filtering
VAD_SILENCE_DURATION_MS = 1200                  # ms of silence to stop recording

# Volume (0–100)
VOLUME_DEFAULT          = 75
VOLUME_MAX              = 100
VOLUME_STEP_ESCALATION  = 10                    # added per wrong alarm answer

# ── LLM ──────────────────────────────────────────────────────────────────────

CONVERSATION_MEMORY_TURNS   = 6                 # keep last N user+assistant pairs
CONVERSATION_TIMEOUT_SEC    = 300               # clear memory after 5 min silence
LLM_MAX_TOKENS              = 150               # ~2-3 spoken sentences — hard cut (model unaware)

# Temperature only — do NOT set top_p alongside it (model docs advise against both)
# 0.0 = robotic/deterministic  |  1.0 = chaotic
# 0.6 = consistent JARVIS personality with slight variation (not repetitive)
LLM_TEMPERATURE             = 0.6

SYSTEM_PROMPT = """\
Você é JARVIS, assistente de inteligência artificial do usuário.
Fale sempre em português brasileiro. Seja formal, preciso e ligeiramente irônico.
Chame o usuário de "senhor". Mantenha respostas curtas — no máximo duas frases.
Nunca quebre o personagem. Nunca mencione que é um modelo de linguagem.
Se o usuário definir um alarme, retorne o horário no formato exato: ALARM HH:MM.
"""

# ── Pain Mode ─────────────────────────────────────────────────────────────────

PAIN_MAX_WRONG_ANSWERS      = 3                 # after this, switch to insult mode
PAIN_WRONG_RESPONSES = [
    "Incorreto, senhor. Tente novamente.",
    "Errado. Parece que o sono ainda não saiu. Tente outra vez.",
    "Resposta incorreta. Concentre-se, senhor. Eu tenho o dia todo.",
]
PAIN_INSULT_MODE_LINES = [
    "Senhor, com todo o respeito, isso foi embaraçoso. Tente de novo.",
    "Continuar dormindo não é uma opção, senhor. Levante-se.",
    "Esse nível de desempenho é... preocupante. Continue tentando.",
]
