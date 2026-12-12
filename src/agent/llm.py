
from langchain_google_genai import ChatGoogleGenerativeAI

from src.config import GOOGLE_API_KEY, GEMINI_MODEL, FALLBACK_GEMINI_MODEL
from src.api.tools import search_jobs


def create_gemini_model(model_name: str):
    """Create one Gemini model instance."""

    if not GOOGLE_API_KEY:
        raise ValueError(
            "GOOGLE_API_KEY is missing. Check your local .env file."
        )

    return ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=GOOGLE_API_KEY,
        max_retries=3,
        timeout=90,
    )


def get_model_info():
    """Return configured primary and fallback model names."""

    return {
        "primary_model": GEMINI_MODEL,
        "fallback_model": FALLBACK_GEMINI_MODEL,
    }


def get_llm():
    """Return a model chain with a fallback for normal invocations."""

    primary = create_gemini_model(GEMINI_MODEL)
    fallback = create_gemini_model(FALLBACK_GEMINI_MODEL)

    return primary.with_fallbacks([fallback])


def get_structured_llm(output_schema):
    """
    Create structured-output models individually, then add fallback.

    This is important because structured output must be configured
    on each underlying chat model before wrapping them in fallbacks.
    """

    primary = create_gemini_model(GEMINI_MODEL).with_structured_output(
        output_schema
    )

    fallback = create_gemini_model(
        FALLBACK_GEMINI_MODEL
    ).with_structured_output(output_schema)

    return primary.with_fallbacks([fallback])


def get_llm_with_tools():
    """Return both models configured for Adzuna tool calling."""

    primary = create_gemini_model(GEMINI_MODEL).bind_tools(
        [search_jobs]
    )

    fallback = create_gemini_model(
        FALLBACK_GEMINI_MODEL
    ).bind_tools([search_jobs])

    return primary.with_fallbacks([fallback])


# Shared instances used by the application.
llm = get_llm()
llm_with_tools = get_llm_with_tools()
