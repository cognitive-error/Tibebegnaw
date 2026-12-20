import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "development-only-change-me")
    DATABASE_PATH = os.getenv("DATABASE_PATH", str(BASE_DIR / "instance" / "scholarai.db"))

    SCHOLARXIV_API_KEY = os.getenv("SCHOLARXIV_API_KEY", "").strip()
    # Use the canonical host to avoid a www-to-apex redirect that can drop auth headers.
    SCHOLARXIV_BASE_URL = os.getenv("SCHOLARXIV_BASE_URL", "https://scholarxiv.com").rstrip("/")
    SCHOLARXIV_TIMEOUT = float(os.getenv("SCHOLARXIV_TIMEOUT", "25"))
    SCHOLARXIV_MAX_RESULTS = int(os.getenv("SCHOLARXIV_MAX_RESULTS", "8"))

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    GEMINI_BASE_URL = os.getenv(
        "GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta"
    ).rstrip("/")
    GEMINI_TIMEOUT = float(os.getenv("GEMINI_TIMEOUT", "60"))
