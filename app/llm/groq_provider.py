import os

import requests

from app.llm.base import LLMProvider


class GroqProvider(LLMProvider):
    """LLM provider that connects to the Groq Chat API."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str = "https://api.groq.com/openai/v1",
    ) -> None:
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.model = model or os.getenv(
            "GROQ_MODEL", "openai/gpt-oss-20b"
        )
        self.base_url = base_url.rstrip("/")

        if not self.api_key:
            raise ValueError(
                "GROQ_API_KEY is missing. Add it to your .env file."
            )

    def generate(self, messages: list[dict[str, str]]) -> str:
        """Send chat messages to Groq and return the model's response."""

        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0,
                },
                timeout=60,
            )

            response.raise_for_status()
            data = response.json()

            content = data["choices"][0]["message"]["content"]

            if not isinstance(content, str) or not content.strip():
                raise RuntimeError("Groq returned an empty response.")

            return content.strip()

        except requests.RequestException as exc:
            # Avoid printing request headers or credentials.
            raise RuntimeError(
                "Groq API request failed. Check your API key, "
                "model availability, network, and API limits."
            ) from exc
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(
                "Groq returned an unexpected response format."
            ) from exc