
import os
from dotenv import load_dotenv

# Load local .env variables when running on your computer.
load_dotenv()


def get_setting(name, default=None):
    """
    Read configuration from environment variables first,
    then from Streamlit Cloud secrets.
    """

    value = os.getenv(name)

    if value:
        return value

    try:
        import streamlit as st
        value = st.secrets.get(name, default)

        if value not in (None, ""):
            return value

    except Exception:
        # Streamlit secrets may not exist during local execution.
        pass

    return default


# Gemini configuration
GOOGLE_API_KEY = get_setting("GOOGLE_API_KEY")
GEMINI_MODEL = get_setting(
    "GEMINI_MODEL", "gemini-3.5-flash-lite"
)
FALLBACK_GEMINI_MODEL = get_setting(
    "FALLBACK_GEMINI_MODEL", "gemini-3.1-flash-lite"
)

# Adzuna configuration
ADZUNA_APP_ID = get_setting("ADZUNA_APP_ID")
ADZUNA_APP_KEY = get_setting("ADZUNA_APP_KEY")
ADZUNA_COUNTRY = get_setting("ADZUNA_COUNTRY", "in")

# Agent configuration
TARGET_POSTINGS = int(get_setting("TARGET_POSTINGS", 100))
MIN_POSTINGS = int(get_setting("MIN_POSTINGS", 20))
MAX_SEARCH_RETRIES = int(get_setting("MAX_SEARCH_RETRIES", 2))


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
            "Missing configuration: " + ", ".join(missing)
        )

    return True
