import asyncio
import hashlib
import json
import re
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from urllib.parse import urlsplit

import httpx
from pydantic import TypeAdapter, ValidationError

from app.ai.provider import ProviderError
from app.conversation.context import Business
from app.location.distance import straight_line_km
from app.location.models import Coordinates

# Only service-specific tags qualify a repair candidate.
FILTERS = {
    "phone_repair": ['["shop"="mobile_phone"]["repair"="yes"]', '["repair"="mobile_phone"]'],
    "computer_repair": ['["shop"="computer"]["repair"="yes"]', '["repair"="computer"]'],
    "bicycle_repair": ['["service:bicycle:repair"="yes"]["shop"="bicycle"]'],
    "hospital": ['["amenity"="hospital"]', '["healthcare"="hospital"]'],
    "car_repair": ['["shop"="car_repair"]'], "pharmacy": ['["amenity"="pharmacy"]'],
    "cafe": ['["amenity"="cafe"]'], "bakery": ['["shop"="bakery"]'],
    "electrician": ['["craft"="electrician"]'], "plumber": ['["craft"="plumber"]'],
}
ROWS = TypeAdapter(list[Business])


def clean(value):
    return " ".join(value.split())[:200] if isinstance(value, str) and value.strip() else None


def phone_number(raw, country):
    if not raw:
        return None
    value = re.sub(r"[\s().-]", "", raw)
    if value.startswith("00"):
        value = "+" + value[2:]
    if country == "IN" and re.fullmatch(r"0?[6-9]\d{9}", value):
        value = "+91" + value[-10:]
    return value if re.fullmatch(r"\+?[1-9]\d{6,14}", value) else None


class BusinessProvider(ABC):
    @abstractmethod
    async def search(self, category, point, radius_km) -> list[Business]:
        """Return attributed records within a bounded area or raise ProviderError."""


def normalize(element, category, point, now):
    tags = element.get("tags") or {}
    name = clean(tags.get("name"))
    kind, ident = element.get("type"), element.get("id")
    if not name or kind not in {"node", "way", "relation"} or type(ident) is not int or ident <= 0:
        return None
    center = element.get("center", element)
    coords = Coordinates(latitude=center["lat"], longitude=center["lon"])
    addr = [clean(tags.get("addr:" + key)) for key in ("housenumber", "street", "suburb", "city", "postcode")]
    website = clean(tags.get("contact:website") or tags.get("website"))
    if website and (urlsplit(website).scheme not in {"http", "https"} or not urlsplit(website).hostname):
        website = None
    row = Business(business_id=f"osm:{kind}:{ident}", name=name, category=category,
                    address=clean(tags.get("addr:full")) or ", ".join(filter(None, addr)) or None,
                    phone=phone_number(clean(tags.get("contact:phone") or tags.get("phone")), tags.get("addr:country")),
                    coordinates=coords, website=website, opening_hours=clean(tags.get("opening_hours")),
                    distance_km=straight_line_km(point, coords), retrieved_at=now,
                    updated_at=element.get("timestamp"),
                    sources=[f"https://www.openstreetmap.org/{kind}/{ident}"])
    for field in ("name", "category", "address", "phone", "website", "coordinates", "opening_hours", "distance_km"):
        if getattr(row, field) is not None:
            row.field_sources[field] = list(row.sources)
    return row


class Overpass(BusinessProvider):
    def __init__(self, endpoint, client, redis):
        self.endpoint, self.client, self.redis = endpoint, client, redis

    async def search(self, category, point, radius_km):
        around = f"(around:{int(radius_km*1000)},{point.latitude:.5f},{point.longitude:.5f})"
        selectors = "".join(f'nwr{tags}["name"]{around};' for tags in FILTERS[category])
        query = f"[out:json][timeout:8];({selectors});out meta center 60;"
        key = "business:osm:" + hashlib.sha256((self.endpoint + query).encode()).hexdigest()
        if cached := await self.redis.get(key):
            return ROWS.validate_json(cached)
        if not await self.redis.set("business:overpass:slot", "1", nx=True, ex=10):
            raise ProviderError("rate_limited", "Map discovery is busy. Try again shortly.")
        try:
            async with asyncio.timeout(12):
                async with self.client.stream("POST", self.endpoint, data={"data":query},
                                              headers={"User-Agent":"VaaniAI/1.0 local discovery"}) as response:
                    if response.status_code == 429:
                        raise ProviderError("rate_limited", "Map discovery is temporarily rate limited.")
                    response.raise_for_status()
                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        body.extend(chunk)
                        if len(body) > 100_000:
                            raise ProviderError("provider_failure", "Map response exceeded the discovery limit.")
            payload = json.loads(body)
            if not isinstance(payload, dict) or "remark" in payload or not isinstance(payload.get("elements"), list):
                raise ValueError("incomplete response")
            rows = []
            now = datetime.now(timezone.utc)
            for element in payload["elements"][:60]:
                try:
                    row = normalize(element, category, point, now)
                except (KeyError, ValueError, AttributeError, TypeError, ValidationError):
                    continue
                if row and row.distance_km <= radius_km:
                    rows.append(row)
        except (TimeoutError, httpx.TimeoutException) as exc:
            raise ProviderError("timeout", "Map lookup timed out.") from exc
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
            raise ProviderError("provider_failure", "Map discovery is unavailable.") from exc
        await self.redis.set(key, ROWS.dump_json(rows), ex=600)
        return rows
