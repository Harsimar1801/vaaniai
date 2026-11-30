from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from app.schemas.chat import ChatRequest


class ProviderError(Exception):
    def __init__(self, code: str, message: str, retry_after: int | None = None):
        super().__init__(message)
        self.code = code
        self.retry_after = retry_after


class LLMProvider(ABC):
    @abstractmethod
    def stream(self, request: ChatRequest) -> AsyncIterator[str]:
        """Yield visible assistant text and close upstream when cancelled."""

    @abstractmethod
    async def classify(self, session, message):
        """Return a validated context decision for the current utterance."""

    @abstractmethod
    async def check(self) -> None:
        """Raise ProviderError when the configured primary cannot be used."""
