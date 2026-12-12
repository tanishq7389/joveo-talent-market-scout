
import os
from dotenv import load_dotenv

# Load environment variables from the root .env file
load_dotenv()

# Gemini configuration
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
FALLBACK_GEMINI_MODEL = os.getenv(
    "FALLBACK_GEMINI_MODEL",
    "gemini-3.1-flash-lite",
)

# Adzuna configuration
ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID")
ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY")

ADZUNA_COUNTRY = os.getenv("ADZUNA_COUNTRY", "in")
# Agent configuration
TARGET_POSTINGS = int(os.getenv("TARGET_POSTINGS", "100"))
MIN_POSTINGS = int(os.getenv("MIN_POSTINGS", "20"))
MAX_SEARCH_RETRIES = int(os.getenv("MAX_SEARCH_RETRIES", "2"))


def validate_config():
    """Check whether the required API credentials are configured."""

    missing = []

    if not GOOGLE_API_KEY:
        missing.append("GOOGLE_API_KEY")

    if not ADZUNA_APP_ID:
        missing.append("ADZUNA_APP_ID")

    if not ADZUNA_APP_KEY:
        missing.append("ADZUNA_APP_KEY")

    if missing:
        raise ValueError(
            "Missing environment variables: " + ", ".join(missing)
        )

    return True
