import asyncio
import threading
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.provider import ProviderError
from app.config.settings import Settings
from app.conversation.context import Business, Decision, Task
from app.location.distance import straight_line_km
from app.location.geocoding import Nominatim
from app.location.models import Coordinates, Place
from app.main import create_app
from app.speech.transcription import Recognition


class Cache:
    def __init__(self):
        self.values = {}

    async def get(self, key):
        return self.values.get(key)

    async def set(self, key, value, *, ex=None, px=None, nx=False):
        if nx and key in self.values:
            return False
        self.values[key] = value
        return True


@pytest.mark.parametrize("spoken,alternate,mapped", [
    ("Kaatpaadi, Velur", "Katpadi, Vellore", "Katpadi, Vellore, Tamil Nadu, India"),
    ("Vaylore, Tamil Nadu", "Vellore, Tamil Nadu", "Vellore, Tamil Nadu, India"),
    ("Velacheri, Chinnai", "Velachery, Chennai", "Velachery, Chennai, Tamil Nadu, India"),
    ("चेन्नई", "Chennai", "Chennai, Tamil Nadu, India"),
    ("वेला छेरी, चेन्नई के पास।", "Velachery, Chennai", "Velachery, Chennai, Tamil Nadu, India"),
    ("Kaylambakkum", "Kelambakkam", "Kelambakkam, Chengalpattu, Tamil Nadu, India"),
    ("Katpaadi Junction, Velur", "Katpadi Junction, Vellore", "Katpadi Junction, Vellore, Tamil Nadu, India"),
])
def test_spoken_locality_variant_still_requires_confirmation(spoken, alternate, mapped):
    from unittest.mock import AsyncMock
    from app.location.geocoding import lookup, spelling_suggestion
    geo = AsyncMock()
    place = Place(display_name=mapped, coordinates=Coordinates(latitude=13, longitude=80))
    geo.search_india.side_effect = [[Place(display_name="Unrelated city, India", coordinates=place.coordinates)], [place]]
    assert spelling_suggestion(spoken) == alternate
    result = asyncio.run(lookup(geo, spoken, "spoken", india=True))
    assert [call.args[0] for call in geo.search_india.await_args_list] == [spoken, alternate]
    assert result.status == "choose" and result.query == spoken and result.candidates == [place]


def test_rank_fuzzy_locality_and_require_district():
    from app.location.geocoding import rank_spoken
    point = Coordinates(latitude=13, longitude=80)
    right = Place(display_name="Katpadi, Vellore, Tamil Nadu, India", coordinates=point)
    wrong = Place(display_name="Katpadi, Other District, India", coordinates=point)
    assert rank_spoken("Kaatpaadi, Velur", [wrong, right]) == [right]
    assert rank_spoken("Kaatpaadi, Other District", [right, wrong]) == [wrong]


def test_spoken_pin_with_devanagari_digits():
    from app.location.geocoding import indian_pin
    assert indian_pin("पिन कोड ६०० ०४२।") == "600042"
    assert indian_pin("Chennai 600042") is None


def test_nominatim_mapping_caching_and_rate_limit():
    calls = []

    def handler(request):
        assert request.headers["User-Agent"] == "VaaniAI Test"
        assert request.url.params["q"] == "600042"
        calls.append(request)
        return httpx.Response(200, json=[{"display_name":"Velachery, Chennai",
            "lat":"12.98", "lon":"80.22", "address":{"city":"Chennai","suburb":"Velachery"}}])

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            geo = Nominatim("https://location.example", "VaaniAI Test", client, Cache())
            matches = await geo.search("600042")
            assert matches[0].city == "Chennai" and matches[0].locality == "Velachery"
            assert matches == await geo.search("600042")
            with pytest.raises(ProviderError) as error:
                await geo.search("Chennai")
            assert error.value.code == "rate_limited"
            assert len(calls) == 1

    asyncio.run(run())


def test_provider_429_blocks_subsequent_uncached_requests():
    async def run():
        calls = []

        def handler(request):
            calls.append(request)
            return httpx.Response(429, headers={"Retry-After": "180"})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            geo = Nominatim("https://location.example", "VaaniAI Test", client, Cache())
            for query in ("Velachery", "Chennai"):
                with pytest.raises(ProviderError) as error:
                    await geo.search(query)
                assert error.value.code == "rate_limited"
            assert len(calls) == 1

    asyncio.run(run())


def test_bounded_hospital_fallback_filters_and_caches_map_evidence():
    def handler(request):
        assert request.url.params["q"] == "[hospital]" and request.url.params["bounded"] == "1"
        hospital = dict(name="Fixture Hospital", display_name="Fixture Hospital, Fixture City",
                        osm_type="way", osm_id=42, category="amenity", type="hospital", lat=13, lon=80)
        return httpx.Response(200, json=[hospital, {**hospital, "type":"pharmacy"},
                                         {**hospital, "lat":18}, None])

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            geo = Nominatim("https://location.example", "Fixture", client, Cache())
            point = Coordinates(latitude=13, longitude=80)
            rows = await geo.nearby_hospitals(point, 5)
            assert len(rows) == 1 and rows[0].business_id == "osm:way:42"
            assert rows[0].distance_km == 0 and rows[0].phone is None
            assert rows[0].field_sources["name"] == ["https://www.openstreetmap.org/way/42"]
            assert await geo.nearby_hospitals(point, 5) == rows

    asyncio.run(run())


def test_distance_includes_coincident_antimeridian_and_antipodes():
    def coord(lat, lon):
        return Coordinates(latitude=lat, longitude=lon)
    assert straight_line_km(coord(0, 0), coord(0, 0)) == 0
    assert straight_line_km(coord(0, 179), coord(0, -179)) == pytest.approx(222.39, abs=0.01)
    assert straight_line_km(coord(90, 0), coord(-90, 0)) == pytest.approx(20015.11, abs=0.01)


def test_spoken_location_pending_then_confirmation_gps_and_radius():
    class STT:
        async def transcribe(self, *args):
            return Recognition(text="Look near Central Station instead")

    class LLM:
        async def classify(self, session, text):
            return Decision(kind="modify", patch=Task(location="Central Station"))

        async def stream(self, request):
            assert "awaiting user confirmation" in request._context
            yield "Which Central Station did you mean?"

    class Geocoder:
        async def search(self, query):
            if query == "Central Station":
                return [Place(display_name="Central Station, Chennai", city="Chennai"),
                        Place(display_name="Central Station, Sydney", city="Sydney")]
            return []

    app = create_app(Settings(postgres_password="tests"))
    with TestClient(app) as client:
        app.state.geocoder, app.state.stt, app.state.llm = Geocoder(), STT(), LLM()
        session = client.post("/api/v1/sessions").json()["session_id"]
        url = "/api/v1/sessions/" + session
        location = url + "/location"

        async def seed():
            async with app.state.sessions.turn(session) as stored:
                stored.context.task = Task(budget_inr=3000, product_or_device="Nothing Phone 2a",
                                           required_service="repair", urgency="today")
                stored.context.publish([Business(business_id="fixture-old", name="Synthetic past result")])
                stored.context.pending_operations.append("synthetic_search")

        client.portal.call(seed)
        with client.websocket_connect("/ws/voice") as socket:
            socket.send_json({"type":"join", "session_id":session})
            assert socket.receive_json()["type"] == "session_started"
            ids = {"generation_id":str(uuid4()), "version":1}
            socket.send_json({"type":"speech_started", **ids})
            assert socket.receive_json()["type"] == "speech_started"
            socket.send_bytes(bytes(640))
            assert socket.receive_json()["type"] == "audio_received"
            socket.send_json({"type":"speech_ended", **ids})
            for event in ("speech_ended", "processing", "transcription", "ai_response", "ai_response"):
                assert socket.receive_json()["type"] == event

        review = client.get(location).json()
        assert review["current"] is None and review["pending"]["source"] == "spoken"

        def change(revision, action, **fields):
            return client.post(location, json={"revision":revision,"action":action, **fields})

        matches = change(review["revision"], "lookup", query="Central Station", source="spoken").json()
        assert matches["pending"]["status"] == "choose"
        assert len(matches["pending"]["candidates"]) == 2 and matches["current"] is None
        assert change(review["revision"], "confirm", candidate=0).status_code == 409
        confirmed = change(matches["revision"], "confirm", candidate=0).json()
        assert confirmed["current"]["city"] == "Chennai"
        assert confirmed["current"]["confirmed"] is True
        radius = change(confirmed["revision"], "radius", radius_km=10).json()
        assert radius["radius_km"] == 10 and radius["current"]["city"] == "Chennai"
        unmapped = change(radius["revision"], "lookup", query="Unknown fictional locality").json()
        assert unmapped["pending"]["status"] == "unknown"
        gps = change(unmapped["revision"], "gps", coordinates={"latitude":12.9876, "longitude":80.2225},
                     accuracy_m=23).json()
        assert gps["current"]["coordinates"] == {"latitude":12.99,"longitude":80.22}
        assert gps["current"]["accuracy_m"] == 823
        context = client.get(url).json()["context"]
        assert context["results"] == [] and context["pending_operations"] == []
        assert context["task"] | {"location":None, "search_radius_km":None} == Task(
            budget_inr=3000, product_or_device="Nothing Phone 2a", required_service="repair", urgency="today").model_dump()
        assert context["task"]["search_radius_km"] == 10


def test_location_change_fences_inflight_turn():
    app = create_app(Settings(postgres_password="tests"))
    with TestClient(app) as client:
        session = client.post("/api/v1/sessions").json()["session_id"]
        path = "/api/v1/sessions/" + session + "/location"
        current = client.get(path).json()
        entered = threading.Event()
        release = asyncio.Event()

        async def old_turn():
            with pytest.raises(ProviderError):
                async with app.state.sessions.turn(session, "old") as stale:
                    entered.set()
                    await release.wait()
                    stale.context.task.location = "Obsolete place"

        pending = client.portal.start_task_soon(old_turn)
        assert entered.wait(2)
        assert client.post(path, json={"revision":current["revision"], "action":"radius","radius_km":25}).status_code == 200
        client.portal.call(release.set)
        pending.result(timeout=3)
        assert client.get(path).json()["radius_km"] == 25


@pytest.mark.parametrize("spoken", ["Cut Paddy, Well Lord.", "Cut padi, well load."])
def test_geonames_recovers_synthetic_telephone_transcription(spoken):
    from app.location.geocoding import spelling_suggestion
    assert spelling_suggestion(spoken) == "Katpadi, Vellore"


def test_missing_pause_between_locality_and_district():
    from app.location.geocoding import qualified_spelling
    assert qualified_spelling("Cut Paddy Well Lord") == "Katpadi, Vellore"
    assert qualified_spelling("What is the capital of Italy?") is None
