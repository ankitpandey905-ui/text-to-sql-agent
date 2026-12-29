
import requests

from app.llm.base import LLMProvider


class OllamaProvider(LLMProvider):
    """LLM provider that connects to a local Ollama server."""

    def __init__(
        self,
        model: str = "llama3.2:3b",
        base_url: str = "http://127.0.0.1:11434",
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")

    def generate(self, messages: list[dict[str, str]]) -> str:
        """Send chat messages to Ollama and return its response."""

        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                json={
    "model": self.model,
    "messages": messages,
    "stream": False,
    "keep_alive": "10m",
    "options": {
        "temperature": 0,
        "num_predict": 256,
    },
},
                timeout=120,
            )
            response.raise_for_status()
            data = response.json()

            content = data.get("message", {}).get("content", "")
            if not content:
                raise RuntimeError("Ollama returned an empty response.")

            return content.strip()

        except requests.RequestException as exc:
            raise RuntimeError(
                "Could not communicate with Ollama. "
                "Check that Ollama is running and the model is available."
            ) from exc
