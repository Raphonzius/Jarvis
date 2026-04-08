"""
Pain Mode — alarm dismissal challenge engine.
Loads questions from data/challenges.json.
Checks answers with fuzzy tolerance for numbers and short strings.

Usage:
    from core.pain_mode import get_challenge, check_answer
    challenge = get_challenge(difficulty="medium")
    ok = check_answer(challenge, "42")
"""

import json
import random
import logging
import unicodedata
from pathlib import Path

import config

log = logging.getLogger(__name__)

_challenges: list[dict] | None = None


def _load() -> list[dict]:
    global _challenges
    if _challenges is None:
        with open(config.CHALLENGES_PATH, encoding="utf-8") as f:
            _challenges = json.load(f)
    return _challenges


def get_challenge(difficulty: str = "medium") -> dict:
    """
    Return a random challenge dict:
    {
      "question": "Quanto é 17 × 6?",
      "answer": "102",
      "type": "math"          # math | trivia
    }
    """
    pool = [c for c in _load() if c.get("difficulty", "medium") == difficulty]
    if not pool:
        pool = _load()
    return random.choice(pool)


def check_answer(challenge: dict, given: str) -> bool:
    """
    Return True if `given` matches the expected answer.
    - Numbers: parsed and compared (tolerance ±0 for integers)
    - Strings: normalized, lowercased, stripped
    """
    expected = str(challenge["answer"]).strip()
    given = given.strip()

    # Try numeric comparison first
    try:
        return float(_normalize(expected)) == float(_normalize(given))
    except ValueError:
        pass

    # String comparison (normalized)
    return _normalize(expected) == _normalize(given)


def _normalize(text: str) -> str:
    """Lowercase, strip accents, remove punctuation."""
    text = text.lower().strip()
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = "".join(c for c in text if c.isalnum() or c.isspace())
    return text.strip()
