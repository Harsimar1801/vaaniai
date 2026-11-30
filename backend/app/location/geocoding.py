from abc import ABC, abstractmethod
import asyncio
from difflib import SequenceMatcher
from functools import lru_cache
import gzip
from hashlib import sha256
from pathlib import Path

import math
import re
from datetime import datetime, timezone
from unicodedata import decimal, normalize as unicode_normalize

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

    async def search_india(self, query):
        return await self.search(query)


class Nominatim(GeocodingProvider):
    def __init__(self, endpoint, user_agent, client, redis):
        self.endpoint = endpoint.rstrip("/")
        self.user_agent = user_agent.strip()
        self.client = client
        self.redis = redis

    async def search(self, query: str) -> list[Place]:
        return await self.search_places(query, {})

    async def search_india(self, query):
        return await self.search_places(query, {"countrycodes":"in", "accept-language":"en,hi"})

    async def search_places(self, query, scope):
        if not self.endpoint or not self.user_agent:
            raise ProviderError("unavailable", "Place lookup is unavailable.")
        cache = "geo:query:" + sha256(f"{self.endpoint}:{scope}:{query.casefold()}".encode()).hexdigest()
        if cached := await self.redis.get(cache):
            return PLACES.validate_json(cached)
        try:
            rows = await self.request({"q":query, **scope})
            places = []
            seen = set()
            for raw in rows[:5]:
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


    async def request(self, params):
        if not await self.redis.set("geo:nominatim:interval", "1", px=1100, nx=True):
            raise ProviderError("rate_limited", "Place lookup is busy. Try again shortly.")
        try:
            resp = await self.client.get(self.endpoint + "/search",
                params={**params, "format":"jsonv2", "addressdetails":1, "limit":5},
                headers={"User-Agent": self.user_agent}, timeout=5)
            if resp.status_code == 429:
                # Apply the upstream Retry-After across requests from this app.
                delay = resp.headers.get("Retry-After", "")
                seconds = max(60, min(int(delay), 86400)) if delay.isascii() and delay.isdigit() and len(delay) < 8 else 60
                await self.redis.set("geo:nominatim:interval", "1", ex=seconds)
                raise ProviderError("rate_limited", "Place lookup is busy. Try again later.")
            resp.raise_for_status()
            rows = resp.json()
            if not isinstance(rows,list):
                raise ValueError("invalid map response")
            return rows
        except (ValueError,httpx.HTTPError) as exc:
            raise ProviderError("unavailable","Place lookup is unavailable.") from exc

    async def nearby_hospitals(self, point, radius):
        from app.search.business import ROWS, normalize
        if not self.endpoint or not self.user_agent:
            return []
        dy = radius / 110
        dx = dy / max(0.01, math.cos(math.radians(point.latitude)))
        box = f"{point.longitude-dx:.5f},{point.latitude+dy:.5f},{point.longitude+dx:.5f},{point.latitude-dy:.5f}"
        key = "geo:hospitals:" + sha256(f"{self.endpoint}:{box}:{radius}".encode()).hexdigest()
        if cached := await self.redis.get(key):
            return ROWS.validate_json(cached)
        rows = []
        for raw in await self.request({"q":"[hospital]", "viewbox":box,"bounded":1}):
            if not isinstance(raw, dict) or raw.get("type") != "hospital" or raw.get("category",raw.get("class")) not in ("amenity","healthcare"):
                continue
            try:
                row = normalize({"type":raw["osm_type"],"id":int(raw["osm_id"]),"lat":raw["lat"],"lon":raw["lon"],
                                 "tags":{"name":raw["name"],"addr:full":raw["display_name"]}},
                                "hospital",point,datetime.now(timezone.utc))
            except (ValueError,KeyError,TypeError):
                continue
            if row and row.distance_km <= radius:
                rows.append(row)
        await self.redis.set(key, ROWS.dump_json(rows), ex=600)
        return rows


def indian_pin(text):
    text = re.sub(r"(?:pin(?:\s*code)?|पिन\s*कोड)\s*[:#-]?\s*", "", text, flags=re.I)
    digits = re.sub(r"\s+", "", text.strip(" .!?।"))
    if digits.isdecimal() and len(digits) == 6:
        value = "".join(str(decimal(char)) for char in digits)
        if value[0] != "0":
            return value
    return None


def place_parts(query):
    parts = re.split(r",|\s+(?:in|near)\s+", query, flags=re.I)
    parts = [re.sub(r"\s+(?:के पास|के नज़दीक|mein|ke paas)$", "",
                    part.strip(" .!?।"), flags=re.I) for part in parts]
    return list(filter(None, parts))


def name_key(text):
    text = re.sub(r"\s+(?:district|ज़िला|जिला)$", "", text.strip(), flags=re.I)
    text = re.sub(r"^state of\s+", "", text, flags=re.I)
    return "".join(char for char in unicode_normalize("NFC", text.casefold())
                   if char.isalnum() or "\u0900" <= char <= "\u097f")


DEVANAGARI_CONSONANTS = dict(zip(
    "कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह",
    "k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h".split(),
))


def consonants(value):
    if any("\u0900" <= char <= "\u097f" for char in value):
        value = "".join(DEVANAGARI_CONSONANTS.get(char, "n" if char in "ंँ" else "")
                        if "\u0900" <= char <= "\u097f" else char for char in value)
    value = re.sub(r"c(?=[aou])", "k", value)
    value = re.sub(r"[aeiouy]", "", value)
    value = value.translate(str.maketrans("vtdq", "wddk"))
    return re.sub(r"(.)\1+", r"\1", value)


def name_similarity(a, b):
    if a == b:
        return 1.0
    if min(len(a), len(b)) < 4:
        return 0.0
    literal = SequenceMatcher(None, a, b).ratio()
    left, right = consonants(a), consonants(b)
    if len(left) >= 3 and left == right:
        return max(.85, literal)
    return literal


def rank_spoken(query, places):
    parts = [name_key(part) for part in place_parts(query) if name_key(part)]
    if not parts:
        return []
    scored = []
    for place in places:
        address = [name_key(part) for part in place.display_name.split(",")]
        for label in (place.locality, place.city):
            if label:
                address.append(name_key(label))
        # Require the locality or landmark AND every supplied qualifier.
        scores = [max((name_similarity(part, label) for label in address), default=0) for part in parts]
        if place.coordinates and all(score >= .76 for score in scores):
            primary = name_similarity(parts[0], address[0])
            scored.append((sum(scores)/len(scores) + .1*primary, place))
    return [place for _, place in sorted(scored, key=lambda row: row[0], reverse=True)]


@lru_cache(maxsize=1)
def spelling_index():
    index = {}
    with gzip.open(Path(__file__).with_name("india-spellings.tsv.gz"), "rt", encoding="utf-8") as source:
        for line in source:
            name, district, state, aliases = line.rstrip("\n").split("\t")
            for label in (name, *aliases.split("|")):
                key = name_key(label)
                if key:
                    index.setdefault(consonants(key), []).append((key, name, district, state))
    return index


def qualifier_similarity(part, qualifier):
    left, right = name_key(part), name_key(qualifier)
    literal = name_similarity(left, right)
    a, b = consonants(left), consonants(right)
    # A second geographic name can disambiguate an exact locality phonetic key.
    # Allow one misheard ending only within that locality’s real district/state.
    if min(len(a), len(b)) >= 3 and a[:2] == b[:2] and abs(len(a)-len(b)) <= 1:
        if a[:-1] == b[:-1] or a.startswith(b) or b.startswith(a):
            return max(.77, literal)
    return literal


def spelling_suggestion(query):
    parts = place_parts(query)
    if not parts or indian_pin(query):
        return None
    head, suffix = parts[0], ""
    landmark = re.fullmatch(r"(.+?)(\s+(?:junction|railway station|station|airport|temple|university))", head, re.I)
    if landmark:
        head, suffix = landmark.groups()
    key = name_key(head)
    scored = []
    for indexed, name, district, state in spelling_index().get(consonants(key), ()):
        qualifiers = tuple(filter(None, (district, state, "India")))
        matches = [max((qualifier_similarity(part, q), q) for q in qualifiers)
                   for part in parts[1:]]
        if name_similarity(key, indexed) < .76 or any(score < .76 for score, _ in matches):
            continue
        exact_script = SequenceMatcher(None, key, indexed).ratio()
        score = name_similarity(key, indexed) + .1*exact_script + sum(s for s, _ in matches)
        qualified = ", ".join(dict.fromkeys([name + suffix, *(
            re.sub(r"^state of\s+", "", q, flags=re.I) for _, q in matches)]))
        scored.append((score, qualified))
    if scored:
        best = max(score for score, _ in scored)
        options = {label for score, label in scored if score == best}
        if len(options) == 1:
            return next(iter(options))
    return None


def qualified_spelling(text):
    if len(text) > 160 or len(text.split()) > 12:
        return None
    if len(place_parts(text)) > 1:
        return spelling_suggestion(text)
    # ASR often omits the pause between a locality and its district. Accept
    # a split only if the index independently supports both geographic parts.
    words = text.strip(" .!?।").split()
    if not 2 <= len(words) <= 6:
        return None
    options = {candidate for i in range(1, len(words))
               if (candidate := spelling_suggestion(" ".join(words[:i]) + ", " + " ".join(words[i:])))}
    return options.pop() if len(options) == 1 else None


async def lookup(provider, query, source, *, alternate=None, india=False):
    try:
        if india:
            search = provider.search_india
            query_for_map = indian_pin(query) or query
            candidates = rank_spoken(query_for_map, await search(query_for_map))
            if not candidates and not indian_pin(query_for_map):
                indexed = await asyncio.to_thread(spelling_suggestion, query_for_map)
                alternate = next((form for form in (indexed, alternate)
                                  if form and form.casefold() != query_for_map.casefold()), None)
            if not candidates and alternate and alternate.casefold() != query_for_map.casefold():
                if isinstance(provider, Nominatim):
                    # Respect the same Redis-backed Nominatim limit as website lookup.
                    await asyncio.sleep(1.1)
                candidates = rank_spoken(alternate, await search(alternate))
        else:
            candidates = await provider.search(query)
    except ProviderError as exc:
        status = "rate_limited" if exc.code == "rate_limited" else "unavailable"
        return Lookup(query=query, source=source, status=status)
    return Lookup(query=query, source=source, status="choose" if candidates else "unknown", candidates=candidates)
