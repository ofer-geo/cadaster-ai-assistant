import os

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_FALLBACK_MODELS = "gemini-flash-lite-latest,gemini-3.1-flash-lite,gemini-3.6-flash"

# Retries per model before moving on to the next fallback model.
# Kept low so an overloaded model (503) fails over quickly instead of
# holding the request open for a minute.
MAX_RETRIES_PER_MODEL = int(os.getenv("GEMINI_MAX_RETRIES", "0"))


def _build_model(name: str) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=name,
        temperature=0,
        google_api_key=os.environ["GOOGLE_API_KEY"],
        max_retries=MAX_RETRIES_PER_MODEL,
        timeout=20,
    )


def get_model_names() -> list[str]:
    """Primary model first, then fallbacks, configurable via env vars."""

    primary = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip()
    fallbacks = [
        name.strip()
        for name in os.getenv(
            "GEMINI_FALLBACK_MODELS", DEFAULT_FALLBACK_MODELS
        ).split(",")
        if name.strip() and name.strip() != primary
    ]
    return [primary, *fallbacks]


def get_models() -> list[ChatGoogleGenerativeAI]:
    """Create the primary LLM followed by its fallback LLMs."""

    return [_build_model(name) for name in get_model_names()]


def get_model() -> ChatGoogleGenerativeAI:
    """Create and return the primary LLM."""

    return get_models()[0]
