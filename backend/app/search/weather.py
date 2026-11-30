import asyncio
from datetime import datetime, timezone

import httpx
from pydantic import BaseModel, Field

from app.ai.provider import ProviderError
from app.search.provider import SearchProvider, SearchQuery
from app.search.source import Source


class Current(BaseModel):
    time: int
    temperature_2m: float = Field(ge=-120, le=80, allow_inf_nan=False)
    precipitation: float = Field(ge=0, allow_inf_nan=False)


# Shared counters use fixed windows with half of the published limits for boundary bursts.
QUOTA = """
for i=1,4 do
  if tonumber(redis.call('GET',KEYS[i]) or 0) >= tonumber(ARGV[i]) then return 0 end
end
for i=1,4 do
  if redis.call('INCR',KEYS[i]) == 1 then redis.call('EXPIRE',KEYS[i],ARGV[4+i]) end
end
return 1
"""


class OpenMeteo(SearchProvider):
    endpoint = "https://api.open-meteo.com/v1/forecast"

    def __init__(self, client, redis):
        self.client = client
        self.redis = redis

    async def search(self, query: SearchQuery) -> list[Source]:
        if not query.location:
            raise ProviderError("location_required", "Confirm a mapped location or share approximate GPS.")
        lat, lon = round(query.location.latitude, 2), round(query.location.longitude, 2)
        key = f"weather:current:{lat}:{lon}"
        cached = await self.redis.get(key)
        if cached:
            return [Source.model_validate_json(cached)]
        quota_keys = ["weather:quota:" + period for period in ("minute", "hour", "day", "month")]
        if not await self.redis.eval(QUOTA, 4, *quota_keys, 300, 2500, 5000, 150000, 60, 3600, 86400, 2678400):
            raise ProviderError("rate_limited", "Weather request limit reached.")
        try:
            async with asyncio.timeout(query.timeout):
                response = await self.client.get(self.endpoint, params={"latitude": lat, "longitude": lon,
                    "current": "temperature_2m,precipitation", "timeformat": "unixtime"})
            if response.status_code == 429:
                raise ProviderError("rate_limited", "Weather provider is busy.")
            response.raise_for_status()
            payload = response.json()
            if not payload.get("current"):
                return []
            units = payload["current_units"]
            if units["temperature_2m"] != "°C" or units["precipitation"] != "mm":
                raise ValueError("Unexpected units")
            current = Current.model_validate(payload["current"])
            now = datetime.now(timezone.utc)
            valid = datetime.fromtimestamp(current.time, timezone.utc)
            if not -900 <= (now - valid).total_seconds() <= 3600:
                raise ProviderError("stale_data", "Current weather data is unavailable.")
            snippet = f"{current.temperature_2m:g} °C and {current.precipitation:g} mm precipitation for the current interval."
            source = Source(title="Current weather estimate", url=str(response.request.url), snippet=snippet,
                            provider="Open-Meteo", source_type="weather_model", valid_at=valid,
                            retrieved_at=now, temperature_c=current.temperature_2m, precipitation_mm=current.precipitation)
        except (TimeoutError, httpx.TimeoutException) as exc:
            raise ProviderError("timeout", "Weather request timed out.") from exc
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError, OverflowError, OSError) as exc:
            raise ProviderError("provider_failure", "Weather data could not be verified.") from exc
        await self.redis.set(key, source.model_dump_json(), ex=min(300, max(1, int(3600-(now-valid).total_seconds()))))
        return [source]
