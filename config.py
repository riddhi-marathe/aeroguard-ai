import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "local-development-only")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    AQI_API_KEY = os.getenv("AQI_API_KEY", "")
    DATABASE_ENABLED = os.getenv("DATABASE_ENABLED", "false").lower() == "true"
    DATABASE_PATH = os.getenv("DATABASE_PATH", "aeroguard.db")
    DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    PORT = int(os.getenv("PORT", "5000"))