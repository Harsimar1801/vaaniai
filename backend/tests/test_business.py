import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest

from app.ai.provider import ProviderError
from app.conversation.context import Context, Decision, Task
from app.location.models import Coordinates, Location
from app.ranking.business import rank
from app.search.business import Overpass, normalize
from app.search.discovery import discover

POINT = Coordinates(latitude=13, longitude=80)
NOW = datetime.now(timezone.utc)


def fictional(ident, lat=13.001, **tags):
    return {"type":"node", "id":ident, "lat":lat,"lon":80,
            "tags":{"name":"Fictional Repairs","repair":"mobile_phone", **tags}}


def mapped(element):
    return normalize(element, "phone_repair", POINT, NOW)


def test_normalization_dedup_and_conflicts():
    one = mapped(fictional(1, phone="98765 43210", **{"addr:country":"IN","addr:full":"1   Fictional Lane"}))
    two = mapped(fictional(2, phone="+91 98765 43210", **{"addr:full":"1 Fictional Lane"}))
    assert one.phone == two.phone == "+919876543210"
    assert one.address == two.address
    assert one.price_inr is one.availability is one.rating is None
    two.price_inr, one.price_inr = 100, 200
    merged, = rank([two,one], Task(business_category="phone_repair"))
    assert merged.business_id == "osm:node:1"
    assert merged.sources == one.sources + two.sources
    assert merged.price_inr is None and merged.conflicts == ["price_inr"]


def test_budget_and_missing_values():
    near = mapped(fictional(1))
    far = mapped(fictional(2,13.012))
    near.price_inr = 100
    task = Task(business_category="phone_repair", budget_inr=200)
    assert [r.business_id for r in rank([far,near],task)] == [near.business_id,far.business_id]
    task.budget_inr = 50
    assert [r.business_id for r in rank([near,far],task)] == [far.business_id]


def test_real_adapter_and_provider_error():
    async def run(status):
        def respond(request):
            assert request.url.host == "map.example"
            return httpx.Response(status,json={"elements":[fictional(1),fictional(2,23)]})
        cache = AsyncMock()
        cache.get.return_value = None
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            return await Overpass("https://map.example/api",client,cache).search("phone_repair",POINT,5)
    assert len(asyncio.run(run(200))) == 1
    with pytest.raises(ProviderError) as exc:
        asyncio.run(run(429))
    assert exc.value.code == "rate_limited"


def test_discovery_revisions_more_candidates_and_cancellation():
    async def run():
        ctx = Context(task=Task(business_category="phone_repair",budget_inr=500))
        ctx.location.current = Location(source="gps",display_name="Approximate",coordinates=POINT,confirmed=True)
        provider = AsyncMock()
        provider.search.return_value = [mapped(fictional(i,13+i/1000)) for i in range(1,6)]
        await discover(ctx,[provider])
        assert len(ctx.results) == 5 and ctx.visible_count == 3
        seen = ctx.snapshot_id
        ctx.apply(Decision(kind="reference",reference="second"), seen)
        assert ctx.selected_business == "osm:node:2"
        ctx.apply(Decision(kind="modify",patch=Task(budget_inr=300)),None)
        assert ctx.results == [] and ctx.task.business_category == "phone_repair"
        await discover(ctx,[provider])
        ctx.apply(Decision(kind="reference",reference="first"), seen)
        assert ctx.selected_business is None
        ctx.apply(Decision(kind="reference",reference="cheapest"),ctx.snapshot_id)
        assert ctx.selected_business is None
        ctx.set_location(ctx.location, "New location")
        assert ctx.results == [] and ctx.task.budget_inr == 300
        started = asyncio.Event()
        async def delayed(*args):
            started.set()
            await asyncio.Future()
        provider.search.side_effect = delayed
        work = asyncio.create_task(discover(ctx,[provider]))
        await started.wait()
        work.cancel()
        with pytest.raises(asyncio.CancelledError):
            await work
        assert ctx.results == []
    asyncio.run(run())


def test_chat_and_location_refresh_share_one_snapshot():
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.config.settings import Settings

    app = create_app(Settings(postgres_password="tests"))
    provider = AsyncMock()
    provider.search.return_value = [mapped(fictional(i,13+i/1000)) for i in range(1,6)]
    with TestClient(app) as client:
        app.state.business_providers = [provider]
        app.state.llm = AsyncMock()
        create = client.post("/api/v1/sessions", json={}).json()
        sid = create["session_id"]
        base = "/api/v1/sessions/" + sid

        def chat(decision, snapshot=None):
            app.state.llm.classify.return_value = decision
            response = client.post("/api/v1/chat", json={
                "session_id":sid, "request_id":str(uuid4()), "generation_id":str(uuid4()),
                "messages":[{"role":"user","content":"Fictional test request"}], "result_snapshot_id":snapshot})
            assert '"type":"done"' in response.text
            return client.get(base + "/businesses").json()

        initial = chat(Decision(kind="new_task", retrieval="business",
                            patch=Task(business_category="phone_repair",product_or_device="Fixture phone")))
        assert not initial["results"] and "location" in initial["status"]
        def locate(latitude):
            revision = client.get(base+"/location").json()["revision"]
            response = client.post(base+"/location",json={"action":"gps","revision":revision,
                "coordinates":{"latitude":latitude,"longitude":80},"accuracy_m":20})
            assert response.is_success
        locate(13)
        first = client.get(base+"/businesses").json()
        assert len(first["results"]) == 3 and first["total"] == 5
        assert first["results"][0]["field_sources"]["name"] == first["results"][0]["sources"]
        more = chat(Decision(kind="follow_up", retrieval="more_businesses"))
        assert len(more["results"]) == 5 and more["snapshot"] != first["snapshot"]
        chat(Decision(kind="reference",reference="second"), more["snapshot"])
        assert client.get(base).json()["context"]["selected_business"] == more["results"][1]["business_id"]
        edited = chat(Decision(kind="modify",patch=Task(budget_inr=200)))
        assert edited["snapshot"] != more["snapshot"]
        locate(14)
        assert provider.search.await_count == 3
        chat(Decision(kind="reference",reference="first"), edited["snapshot"])
        context = client.get(base).json()["context"]
        assert context["selected_business"] is None
        assert context["task"]["budget_inr"] == 200 and context["task"]["product_or_device"] == "Fixture phone"


def test_hospital_clarification_and_emergency():
    from app.api.chat import emergency_reply
    ctx = Context(task=Task(business_category="hospital"))
    text = asyncio.run(discover(ctx, [], language="hi-IN"))
    assert "शहर" in text and not ctx.results
    assert "112" in emergency_reply("मुझे एंबुलेंस चाहिए","hi-IN")
    assert not emergency_reply("पास में अस्पताल कहाँ है?","hi-IN")


def test_hindi_pause_preserves_one_utterance():
    from app.telephony.media import Segments
    vad = Segments(16000,10)
    sound = bytes([0,16])*1600
    mixed = sound + bytes(22400) + sound + bytes(25600)
    assert [kind for kind,_ in vad.push(mixed,silence_frames=40)] == ["onset","utterance"]


def test_source_retry_announced_only_while_attempting_another_provider():
    from contextlib import asynccontextmanager
    from app.api.chat import business_detail

    async def run():
        stages = []
        @asynccontextmanager
        async def stage(name):
            stages.append(name)
            yield
        ctx = Context(task=Task(business_category="hospital"))
        primary, fallback = AsyncMock(), AsyncMock()
        primary.search.side_effect = ProviderError("timeout", "The map provider timed out.")
        row = mapped(fictional(777)).model_copy(update={"category": "hospital"})
        fallback.nearby_hospitals.return_value = [row]
        await discover(ctx, [primary], geocoder=fallback, stage=stage)
        assert stages == []
        ctx.location.current = Location(source="gps", display_name="Test point", coordinates=POINT, confirmed=True)
        await discover(ctx, [primary], geocoder=fallback, stage=stage)
        assert stages == ["business_search", "retry_source"]
        assert row.name in ctx.business_status
        assert "verified" in business_detail(row, "opening_hours", "en-IN")
        assert "straight-line distance" in business_detail(row, "distance_km", "en-IN")
    asyncio.run(run())
