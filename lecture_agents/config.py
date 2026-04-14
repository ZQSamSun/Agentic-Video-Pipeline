"""Load environment and defaults."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

REPO_ROOT = Path(__file__).resolve().parent.parent

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "").strip()
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "").strip()

DEFAULT_GEMINI_MODEL = os.getenv("LECTURE_GEMINI_MODEL", "gemini-2.5-flash").strip()
DEFAULT_GEMINI_TTS_MODEL = os.getenv("LECTURE_GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts").strip()
DEFAULT_GEMINI_VOICE_NAME = os.getenv("LECTURE_GEMINI_VOICE_NAME", "Kore").strip()

DEFAULT_ELEVENLABS_MODEL = os.getenv("LECTURE_ELEVENLABS_MODEL", "eleven_multilingual_v2").strip()
