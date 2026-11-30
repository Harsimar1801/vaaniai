import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.provider import ProviderError
from app.config.settings import Settings
from app.conversation.context import Business, Context, Task
from app.location.models import Location
from app.search.provider import SearchQuery
from app.search.tavily import Tavily
from app.telephony.exotel import create_ingress
from app.telephony.forward import Forward
from app.telephony.memory import PhoneMemory
from test_exotel import HEADERS, SECRET


def test_web_evidence_and_conservative_matching():
    async def run():
        redis = AsyncMock()
        redis.get.return_value = None
        redis.eval.return_value = 1
        hits = [{"title":"Fictional Workshop","url":"https://example.org/service","content":
                 "Test Town. Fictional Model screen repair: ₹3,000. Rating: 4.2/5. Hours: Mon-Fri."}]
        def reply(request):
            assert request.headers["Authorization"] == "Bearer fixture"
            return httpx.Response(200,json={"results":hits*2})
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            provider = Tavily("fixture",client,redis)
            row = Business(name="Fictional Workshop",business_id="fixture",website="https://example.org")
            await provider.enrich([row],Task(product_or_device="Fictional Model",required_service="screen repair"),
                                  Location(display_name="Test Town",source="manual"))
            assert row.price_inr == 3000 and row.rating == 4.2 and row.opening_hours == "Mon-Fri"
            assert row.phone is None and row.field_sources["price_inr"] == [hits[0]["url"]]
            redis.eval.return_value = 31
            with pytest.raises(ProviderError) as exc:
                await provider.search(SearchQuery(query="new query"))
            assert exc.value.code == "rate_limited"
    asyncio.run(run())


def test_forwarding_one_shot_and_verified_profile():
    # Controlled fixture only. No call is placed.
    phone = "+919000000001"
    cfg = Settings(telephony_provider="exotel", exotel_ws_secret=SECRET,exotel_mode="ai",groq_api_key="fixture",
                   exotel_transfer_allowlist=phone,phone_profile_secret=SECRET)
    app = create_ingress(cfg)
    with TestClient(app) as client:
        sid = uuid4().hex
        async def prepare():
            redis = app.state.connections.redis
            from app.telephony.forward import route_key
            await redis.delete(route_key(phone)+":cooldown")
            ctx = Context()
            row = Business(business_id="synthetic:1",name="Fictional",phone=phone,
                           field_sources={"phone":["https://example.org/fixture"]})
            ctx.publish([row])
            forward = Forward(sid,phone)
            assert not (await forward.handle("call the first shop",ctx,ctx.snapshot_id,redis))[1]
            ctx.publish([row])
            assert not (await forward.handle("yes",ctx,ctx.snapshot_id,redis))[1]
            assert "Say yes" in (await forward.handle("call the first shop",ctx,ctx.snapshot_id,redis))[0]
            assert (await forward.handle("yes",ctx,ctx.snapshot_id,redis))[1]
        client.portal.call(prepare)
        path = "/telephony/exotel/destination?CallSid="+sid
        assert client.get(path).status_code == 403
        assert client.get(path,headers=HEADERS).text == phone
        assert client.get(path,headers=HEADERS).text == ""

        async def memory():
            cfg.phone_profile_secret = type(cfg.phone_profile_secret)(uuid4().hex)
            async def open_profile(pin):
                mem = PhoneMemory(app.state,phone)
                await mem.command("open my profile")
                for char in pin:
                    await mem.digit(char)
                return mem
            m = await open_profile("12345678")
            await m.command("save Chennai as my preferred locality")
            assert await app.state.profiles.read(m.token) is None
            assert "saved" in await m.command("yes")
            assert (await open_profile("12340000")).token is None
            m = await open_profile("12345678")
            assert "Chennai" in await m.command("what do you remember about me")
            await m.command("delete my profile")
            assert "deleted" in await m.command("yes")
        client.portal.call(memory)


def test_web_candidate_requires_exact_unambiguous_place_within_radius():
    from app.location.models import Place, Coordinates
    from app.search.source import Source
    from datetime import datetime, timezone

    async def run():
        provider = Tavily("fixture",None,None)
        provider.search = AsyncMock(return_value=[Source(
            title="Fixture Repairs - Test Town",url="https://example.org/repairs",snippet="Phone repair in Test Town",
            provider="Tavily",source_type="web",retrieved_at=datetime.now(timezone.utc))])
        point = Coordinates(latitude=13,longitude=80)
        found = Place(display_name="Fixture Repairs, Test Town",coordinates=point)
        geo = SimpleNamespace(endpoint="fixture",user_agent="test",search=AsyncMock(return_value=[found]))
        loc = Location(display_name="Test Town",coordinates=point,source="manual",confirmed=True)
        task = Task(business_category="phone_repair",budget_inr=3000)
        rows = await provider.candidates(task,loc,1,geo)
        assert len(rows)==1 and rows[0].distance_km==0 and rows[0].price_inr is None
        geo.search.return_value = [found,found]
        assert not await provider.candidates(task,loc,1,geo)
        geo.search.return_value = [found.model_copy(update={"coordinates":Coordinates(latitude=14,longitude=80)})]
        assert not await provider.candidates(task,loc,1,geo)
    asyncio.run(run())
