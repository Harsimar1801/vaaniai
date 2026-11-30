from abc import ABC, abstractmethod
from hashlib import sha256

import httpx
from pydantic import TypeAdapter

from app.ai.provider import ProviderError
from app.location.models import Coordinates, Lookup, Place

PLACES = TypeAdapter(list[Place])
ATTRIBUTION = "© OpenStreetMap contributors"


class GeocodingProvider(ABC):
    @abstractmethod
    async def search(self, query: str) -> list[Place]:
        """Return candidate places in provider order."""


class Nominatim(GeocodingProvider):
    def __init__(self, endpoint, user_agent, client, redis):
        self.endpoint = endpoint.rstrip("/")
        self.user_agent = user_agent.strip()
        self.client = client
        self.redis = redis

    async def search(self, query: str) -> list[Place]:
        if not self.endpoint or not self.user_agent:
            raise ProviderError("unavailable", "Place lookup is unavailable.")
        cache = "geo:query:" + sha256(f"{self.endpoint}:{query.casefold()}".encode()).hexdigest()
        if cached := await self.redis.get(cache):
            return PLACES.validate_json(cached)
        if not await self.redis.set("geo:nominatim:interval", "1", px=1100, nx=True):
            raise ProviderError("rate_limited", "Place lookup is busy. Try again shortly.")
        try:
            resp = await self.client.get(self.endpoint + "/search",
                params={"q": query, "format": "jsonv2", "addressdetails": 1, "limit": 5},
                headers={"User-Agent": self.user_agent}, timeout=5)
            if resp.status_code == 429:
                # Apply the upstream Retry-After across requests from this app.
                delay = resp.headers.get("Retry-After", "")
                seconds = max(60, min(int(delay), 86400)) if delay.isascii() and delay.isdigit() and len(delay) < 8 else 60
                await self.redis.set("geo:nominatim:interval", "1", ex=seconds)
                raise ProviderError("rate_limited", "Place lookup is busy. Try again later.")
            resp.raise_for_status()
            places = []
            seen = set()
            for raw in resp.json()[:5]:
                name = raw["display_name"]
                if isinstance(name, str) and name.casefold() not in seen:
                    address = raw.get("address") or {}
                    city = address.get("city") or address.get("town") or address.get("village") or address.get("municipality")
                    locality = address.get("neighbourhood") or address.get("suburb") or address.get("city_district") or address.get("quarter")
                    place = Place(display_name=name[:500], city=city, locality=locality,
                                  coordinates=Coordinates(latitude=raw["lat"], longitude=raw["lon"]),
                                  attribution=ATTRIBUTION)
                    seen.add(name.casefold())
                    places.append(place)
        except (httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError) as exc:
            raise ProviderError("unavailable", "Place lookup is unavailable.") from exc
        await self.redis.set(cache, PLACES.dump_json(places), ex=86400)
        return places


async def lookup(provider, query, source):
    try:
        candidates = await provider.search(query)
    except ProviderError as exc:
        status = "rate_limited" if exc.code == "rate_limited" else "unavailable"
        return Lookup(query=query, source=source, status=status)
    return Lookup(query=query, source=source, status="choose" if candidates else "unknown", candidates=candidates)
