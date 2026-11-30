from abc import ABC, abstractmethod

from pydantic import BaseModel, ConfigDict, Field

from app.location.models import Coordinates
from app.search.source import Source


class SearchQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=2000)
    location: Coordinates | None = None
    limit: int = Field(default=1, ge=1, le=5)
    timeout: float = Field(default=5, gt=0, le=15)


class SearchProvider(ABC):
    @abstractmethod
    async def search(self, query: SearchQuery) -> list[Source]:
        """Retrieve evidence or raise a structured ProviderError."""
