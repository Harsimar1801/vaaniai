from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


class Source(BaseModel):
    title: str
    url: HttpUrl
    snippet: str
    provider: str
    retrieved_at: datetime
    source_type: Literal["weather_model", "web"]
    published_at: datetime | None = None
    valid_at: datetime | None = None
    temperature_c: float | None = Field(default=None, allow_inf_nan=False)
    precipitation_mm: float | None = Field(default=None, ge=0, allow_inf_nan=False)
