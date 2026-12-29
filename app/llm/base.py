
from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """Common interface for all LLM providers."""

    @abstractmethod
    def generate(self, messages: list[dict[str, str]]) -> str:
        """
        Generate a text response from a list of messages.

        Each message has a role, such as system or user,
        and its content.

        Returns:
            The generated text as a string.
        """
        raise NotImplementedError
