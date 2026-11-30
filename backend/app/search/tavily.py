"""Basic search, with a shared Redis credit ceiling and expiring evidence cache."""
import asyncio
from contextlib import nullcontext
import hashlib
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

import httpx
from pydantic import HttpUrl, TypeAdapter, ValidationError

from app.conversation.context import Business
from app.location.distance import straight_line_km
from app.search.business import phone_number
from app.ai.provider import ProviderError
from app.search.provider import SearchProvider, SearchQuery
from app.search.source import Source

SOURCES = TypeAdapter(list[Source])
QUOTA = """
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], 86400) end
return n
"""


class Tavily(SearchProvider):
    def __init__(self, key, client, redis):
        self.key, self.client, self.redis = key, client, redis

    async def search(self, query):
        digest = hashlib.sha256(f"{query.query.strip().casefold()}:{query.limit}".encode()).hexdigest()
        key = "search:tavily:" + digest
        if cached := await self.redis.get(key):
            return SOURCES.validate_json(cached)
        if not await self.redis.set(key + ":busy", "1", nx=True, ex=16):
            raise ProviderError("rate_limited", "This search is already in progress.")
        if await self.redis.eval(QUOTA, 1, "quota:tavily:daily") > 30:
            raise ProviderError("rate_limited", "The daily search allowance has been reached.")
        try:
            async with asyncio.timeout(query.timeout):
                response = await self.client.post("https://api.tavily.com/search",
                    headers={"Authorization": "Bearer " + self.key},
                    json={"query":query.query[:400], "search_depth":"basic", "max_results":query.limit,
                          "include_answer":False, "include_raw_content":False, "auto_parameters":False})
                if response.status_code in (429,432,433):
                    raise ProviderError("rate_limited", "Web search has reached its provider limit.")
                response.raise_for_status()
                rows = response.json()["results"]
                if not isinstance(rows, list):
                    raise ValueError("bad results")
        except (TimeoutError, httpx.TimeoutException) as exc:
            raise ProviderError("timeout", "Web search timed out.") from exc
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
            raise ProviderError("provider_failure", "Web search is unavailable.") from exc
        sources = {}
        for row in rows[:query.limit]:
            try:
                url = HttpUrl(row["url"])
                if url.username or url.password or not url.host:
                    continue
                source = Source(title=row["title"][:180], url=url, snippet=row["content"][:650],
                                provider="Tavily", retrieved_at=datetime.now(timezone.utc), source_type="web")
            except (KeyError, TypeError, ValidationError):
                continue
            if source.title.strip() and source.snippet.strip():
                sources.setdefault(str(url), source)
        result = list(sources.values())
        await self.redis.set(key, SOURCES.dump_json(result), ex=300)
        return result

    async def candidates(self, task, location, radius, geocoder):
        place = location.locality or location.city or (location.display_name.split(",")[0] if location.source != "gps" else "")
        if not place or not geocoder.endpoint or not geocoder.user_agent:
            return []
        service = task.business_category.replace("_", " ")
        terms = [service, task.required_service, task.product_or_device, place]
        sources = await self.search(SearchQuery(query=" ".join(filter(None,terms))[:400], limit=5))
        for source in sources:
            title = re.split(r" [|–—-] ", source.title)[0].strip()
            evidence = (source.title+" "+source.snippet).casefold()
            if not title or len(title)>80 or place.casefold() not in evidence or not all(
                    term in evidence for term in service.split()):
                continue
            # One bounded geocoding lookup. Demand an exact named place and an in-radius coordinate.
            matches = await geocoder.search(f"{title}, {place}"[:160])
            if len(matches)!=1 or not matches[0].coordinates or matches[0].display_name.split(",")[0].casefold()!=title.casefold():
                return []
            found = matches[0]
            distance = straight_line_km(location.coordinates, found.coordinates)
            if distance > radius:
                return []
            stable = hashlib.sha256(found.display_name.casefold().encode()).hexdigest()
            url = str(source.url)
            map_url = f"https://www.openstreetmap.org/?mlat={found.coordinates.latitude}&mlon={found.coordinates.longitude}"
            return [Business(business_id="place:"+stable,name=title,category=task.business_category,
                             address=found.display_name,coordinates=found.coordinates,distance_km=distance,
                             sources=[url,map_url],retrieved_at=source.retrieved_at,
                             field_sources={"name":[url,map_url],"category":[url],"address":[map_url],
                                            "coordinates":[map_url],"distance_km":[map_url]})]
        return []

    async def enrich(self, rows, task, location, *, stage=lambda name: nullcontext()):
        """Attach branch-specific evidence from a mapped business's listed website."""
        place = location.locality or location.city
        if not place and location.source != "gps":
            place = location.display_name.split(",")[0]
        targets = [row for row in rows if row.website][:5]
        if not place or not targets:
            return
        terms = [task.product_or_device, task.required_service or task.business_category, place,
                 " OR ".join(row.name for row in targets)]
        async with stage("verification"):
            evidence = await self.search(SearchQuery(query=" ".join(filter(None, terms))[:400], limit=5))
        for row in targets:
            host = (urlsplit(row.website).hostname or "").removeprefix("www.")
            for source in evidence:
                snippet = source.snippet
                if (source.url.host.removeprefix("www.") != host or
                        row.name.casefold() not in (source.title + " " + snippet).casefold() or
                        place.casefold() not in snippet.casefold()):
                    continue
                url = str(source.url)
                if url not in row.sources:
                    row.sources.append(url)
                # Only extract explicitly labelled values. Web snippets never authorize a dial destination.
                listed_phone = re.search(r"\b(?:phone|telephone):\s*(\+91[ -]?[6-9][0-9 -]{8,14}[0-9])\b",snippet,re.I)
                if listed_phone and "phone" not in row.conflicts:
                    number = phone_number(listed_phone[1],"IN")
                    if number and re.fullmatch(r"\+91[6-9]\d{9}",number):
                        if row.phone and row.phone != number:
                            row.conflicts.append("phone")
                            number = None
                        row.phone = number
                        row.field_sources.setdefault("phone",[]).append(url)
                fields = {"rating": (r"\brating:\s*([0-5](?:\.\d)?)\s*/\s*5\b", float),
                          "opening_hours": (r"\b(?:opening hours|hours):\s*([^.;|\n]{3,60})(?:[.;|\n]|$)", str)}
                for field, (pattern, convert) in fields.items():
                    match = re.search(pattern, snippet, re.I)
                    if match and field not in row.conflicts:
                        value = convert(match[1])
                        if field == "rating" and value > 5:
                            continue
                        prior = getattr(row, field)
                        if prior is not None and prior != value:
                            row.conflicts.append(field)
                            value = None
                        setattr(row, field, value)
                        row.field_sources.setdefault(field, []).append(url)
                if task.product_or_device and task.required_service:
                    pattern = re.escape(task.product_or_device) + r"\s+" + re.escape(task.required_service) + r"\s*[:=-]\s*₹\s*(\d[\d,]*)(?![\d,]|\.\d)(?=\s*(?:[.;|]|$))"
                    price = re.search(pattern, snippet, re.I)
                    if price and "price_inr" not in row.conflicts:
                        value = float(price[1].replace(",", ""))
                        if row.price_inr not in (None, value):
                            row.conflicts.append("price_inr")
                            value = None
                        row.price_inr = value
                        row.field_sources.setdefault("price_inr", []).append(url)
