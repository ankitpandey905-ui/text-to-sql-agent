
import os

from dotenv import load_dotenv

from app.llm.base import LLMProvider
from app.llm.groq_provider import GroqProvider
from app.llm.ollama_provider import OllamaProvider


def get_llm_provider() -> LLMProvider:
    """Create the LLM provider selected in the environment."""

    load_dotenv()

    provider = os.getenv("LLM_PROVIDER", "ollama").strip().lower()

    if provider == "ollama":
        return OllamaProvider(
            model=os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
            base_url=os.getenv(
                "OLLAMA_BASE_URL",
                "http://127.0.0.1:11434",
            ),
        )

    if provider == "groq":
        return GroqProvider()

    raise ValueError(
        f"Unsupported LLM_PROVIDER: {provider!r}. "
        "Choose 'ollama' or 'groq'."
    )
