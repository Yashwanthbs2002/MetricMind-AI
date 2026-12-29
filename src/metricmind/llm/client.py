"""Create the language model. This is the only file that knows which provider is used."""

from langchain_core.language_models import BaseChatModel

from metricmind.config import get_settings


class LLMNotConfigured(RuntimeError):
    """Raised when an AI feature is used without an API key."""


def get_chat_model() -> BaseChatModel:
    settings = get_settings()
    if settings.gemini_api_key is None:
        raise LLMNotConfigured("GEMINI_API_KEY is not set. Add it to your .env file.")

    # Imported here, because the rest of the application works without it.
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=settings.llm_model,
        api_key=settings.gemini_api_key,
        temperature=1.0,
        timeout=60,
        max_retries=2,
        max_tokens=4096,
    )
