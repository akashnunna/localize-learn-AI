"""Central configuration for Localize Learn AI Flask backend."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Application settings loaded from environment variables with safe defaults."""

    BASE_DIR: Path = BASE_DIR
    UPLOAD_FOLDER: Path = BASE_DIR / "uploads"
    OUTPUT_FOLDER: Path = BASE_DIR / "outputs"
    MODELS_FOLDER: Path = Path(os.getenv("LAMA_MODEL_DIR", str(BASE_DIR / "models")))
    if not MODELS_FOLDER.is_absolute():
        MODELS_FOLDER = (BASE_DIR / MODELS_FOLDER).resolve()

    HOST: str = os.getenv("FLASK_HOST", "127.0.0.1")
    PORT: int = int(os.getenv("FLASK_PORT", "5000"))
    DEBUG: bool = os.getenv("FLASK_DEBUG", "False").lower() in ("1", "true", "yes")

    MAX_FILE_MB: int = int(os.getenv("MAX_FILE_MB", "15"))
    MAX_CONTENT_LENGTH: int = MAX_FILE_MB * 1024 * 1024
    ALLOWED_EXTENSIONS: set[str] = {"png", "jpg", "jpeg"}
    MIN_IMAGE_DIM: int = 32
    MAX_IMAGE_DIM: int = 8000

    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]

    OCR_ENGINE: str = os.getenv("OCR_ENGINE", "easyocr").lower()
    OCR_USE_GPU: str = os.getenv("OCR_USE_GPU", "auto").lower()

    TRANSLATION_PROVIDER: str = os.getenv("TRANSLATION_PROVIDER", "auto").lower()
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()

    INPAINT_ENGINE: str = os.getenv("INPAINT_ENGINE", "lama").lower()
    CLEANUP_MAX_AGE_HOURS: int = int(os.getenv("CLEANUP_MAX_AGE_HOURS", "24"))

    # Supported languages: code -> metadata (name, easyocr code, translator code, script)
    LANGUAGES: dict[str, dict[str, str]] = {
        "auto": {"name": "Auto Detect", "easyocr": "en", "translator": "auto", "script": "latin"},
        "en": {"name": "English", "easyocr": "en", "translator": "en", "script": "latin"},
        "hi": {"name": "Hindi", "easyocr": "hi", "translator": "hi", "script": "devanagari"},
        "te": {"name": "Telugu", "easyocr": "te", "translator": "te", "script": "telugu"},
        "ta": {"name": "Tamil", "easyocr": "ta", "translator": "ta", "script": "tamil"},
        "kn": {"name": "Kannada", "easyocr": "kn", "translator": "kn", "script": "kannada"},
        "ml": {"name": "Malayalam", "easyocr": "en", "translator": "ml", "script": "malayalam"},
        "mr": {"name": "Marathi", "easyocr": "mr", "translator": "mr", "script": "devanagari"},
        "bn": {"name": "Bengali", "easyocr": "bn", "translator": "bn", "script": "bengali"},
        "gu": {"name": "Gujarati", "easyocr": "en", "translator": "gu", "script": "gujarati"},
        "es": {"name": "Spanish", "easyocr": "es", "translator": "es", "script": "latin"},
        "fr": {"name": "French", "easyocr": "fr", "translator": "fr", "script": "latin"},
        "de": {"name": "German", "easyocr": "de", "translator": "de", "script": "latin"},
        "ja": {"name": "Japanese", "easyocr": "ja", "translator": "ja", "script": "cjk"},
        "pt": {"name": "Portuguese", "easyocr": "pt", "translator": "pt", "script": "latin"},
        "ar": {"name": "Arabic", "easyocr": "ar", "translator": "ar", "script": "arabic"},
    }

    SOURCE_LANGUAGES: list[str] = [
        "auto", "en", "hi", "te", "ta", "kn", "ml", "mr", "bn", "gu", "es", "fr", "de", "ja", "pt", "ar"
    ]
    TARGET_LANGUAGES: list[str] = [
        "en", "hi", "te", "ta", "kn", "ml", "mr", "bn", "gu", "es", "fr", "de", "ja", "pt", "ar"
    ]

    @classmethod
    def ensure_directories(cls) -> None:
        """Create required runtime directories if they do not exist."""
        cls.UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
        cls.OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
        cls.MODELS_FOLDER.mkdir(parents=True, exist_ok=True)
