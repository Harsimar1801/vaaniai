from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints

from app.schemas.chat import Envelope

PlaceQuery = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Source = Literal["spoken", "manual", "gps", "saved"]
Radius = Annotated[float, Field(ge=1, le=50)]
LookupStatus = Literal["choose", "unknown", "unavailable", "rate_limited", "review"]


class SpokenPlace(Envelope):
    kind: Literal["place", "unclear", "other"]
    query: PlaceQuery | None = None
    alternate: PlaceQuery | None = None


class Coordinates(Envelope):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Place(Envelope):
    display_name: str = Field(min_length=1, max_length=500)
    city: str | None = None
    locality: str | None = None
    coordinates: Coordinates | None = None
    attribution: str | None = None
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Location(Place):
    accuracy_m: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    source: Source
    confirmed: bool = False


class Lookup(Envelope):
    query: PlaceQuery
    source: Literal["spoken", "manual", "saved"]
    status: LookupStatus
    candidates: list[Place] = Field(default_factory=list, max_length=5)


class LocationState(Envelope):
    revision: UUID = UUID(int=0)
    current: Location | None = None
    pending: Lookup | None = None
    radius_km: float = 5
