import asyncio
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from redis.asyncio import Redis

from app.ai.provider import ProviderError
from app.config.settings import Settings
from app.conversation.context import Business, Context, Decision, Session, Task
from app.conversation.store import Sessions
from app.main import create_app
from app.schemas.chat import Message


def test_patch_followup_replacement_and_cancellation():
    context = Context()
    context.apply(Decision(kind="new_task", patch=Task(required_service="repair",
                  product_or_device="Nothing Phone 2a", location="Kelambakkam",
                  budget_inr=5000, urgency="today")), None)
    context.apply(Decision(kind="modify", patch=Task(location="Velachery", budget_inr=3000)), None)
    task = context.task
    assert (task.required_service, task.product_or_device, task.urgency) == ("repair", "Nothing Phone 2a", "today")
    assert (task.location, task.budget_inr) == ("Velachery", 3000)
    context.apply(Decision(kind="follow_up"), None)
    assert context.task == task
    context.apply(Decision(kind="new_task", patch=Task(required_service="bakery")), None)
    assert context.task == Task(required_service="bakery")
    context.apply(Decision(kind="clarification", patch=Task(location="Adyar")), None)
    assert context.task.location == "Adyar"
    context.apply(Decision(kind="cancel"), None)
    assert context.task == Task()


def test_references_bind_to_the_displayed_snapshot():
    # Synthetic test fixtures. These businesses have no real-world identity.
    listings = [Business(business_id="fixture-a", name="Fixture A", distance_km=2),
                Business(business_id="fixture-b", name="Fixture B", price_inr=75, distance_km=4)]
    context = Context()
    context.publish(listings)
    seen = context.snapshot_id
    for ref, expected in [("first", "fixture-a"), ("second", "fixture-b"), ("cheapest", "fixture-b"),
                          ("nearest", "fixture-a"), ("another", "fixture-b")]:
        context.apply(Decision(kind="reference", reference=ref), seen)
        assert context.selected_business == expected
    context.publish(list(reversed(listings)))
    assert "changed" in context.apply(Decision(kind="reference", reference="first"), seen)
    assert context.selected_business is None


def test_compaction_keeps_task_and_recent_pairs():
    session = Session()
    session.context.task.location = "Velachery"
    for _ in range(8):
        session.remember(Message(role="user", content="u" * 1000), "a" * 1000)
    assert len(session.transcript) == 6
    assert session.compacted_turns == 5
    assert session.context.task.location == "Velachery"


def test_concurrent_updates_and_deletion_during_generation():
    async def run():
        config = Settings(postgres_password="tests")
        async with Redis(host=config.redis_host, port=config.redis_port) as redis:
            store = Sessions(redis, config)
            session = await store.create("ta-IN")
            with pytest.raises(ProviderError, match="ended"):
                async with store.turn(session.session_id) as active:
                    active.language = "hi-IN"
                    with pytest.raises(ProviderError, match="already"):
                        async with store.turn(session.session_id):
                            pytest.fail("Concurrent writer acquired the same session")
                    await store.end(session.session_id)
            with pytest.raises(ProviderError, match="ended"):
                await store.get(session.session_id)
    asyncio.run(run())


@pytest.mark.parametrize("idle,absolute", [(1, 60), (60, 1)])
def test_expiry(idle, absolute):
    with TestClient(create_app(Settings(postgres_password="tests", session_idle_seconds=idle,
                                        session_absolute_seconds=absolute))) as client:
        key = client.post("/api/v1/sessions").json()["session_id"]
        time.sleep(1.1)
        assert client.get("/api/v1/sessions/" + key).status_code == 404


def test_reconnect_isolation_end_and_fresh_call():
    class Assistant:
        async def classify(self, session, message):
            return Decision(kind="modify", patch=Task(location=message))
        async def stream(self, request):
            yield "OK"

    app = create_app(Settings(postgres_password="tests"))
    with TestClient(app) as client:
        app.state.llm = Assistant()
        start = lambda: client.post("/api/v1/sessions").json()["session_id"]
        first, second = start(), start()
        url = "/api/v1/sessions/" + first
        turn = {"type": "start", "session_id": first, "request_id": str(uuid4()),
                "generation_id": str(uuid4()), "messages": [{"role": "user", "content": "Velachery"}]}
        with client.websocket_connect("/ws/chat") as socket:
            socket.send_json(turn)
            assert [socket.receive_json()["type"] for _ in range(3)] == ["started", "delta", "done"]
        state = client.get(url).json()
        assert state["context"]["task"]["location"] == "Velachery"
        assert len(state["transcript"]) == 2
        with client.websocket_connect("/ws/chat") as socket:
            socket.send_json({**turn, "generation_id": str(uuid4())})
            assert [socket.receive_json()["type"] for _ in range(3)][-1] == "done"
        assert len(client.get(url).json()["transcript"]) == 4
        assert client.get("/api/v1/sessions/" + second).json()["transcript"] == []
        assert client.delete(url).status_code == client.delete(url).status_code == 204
        assert client.get(url).status_code == 404
        expired_turn = {k: v for k, v in turn.items() if k != "type"}
        failure = client.post("/api/v1/chat", json=expired_turn)
        assert failure.json()["code"] == "session_ended"
        fresh = start()
        assert fresh not in {first, second}
        assert client.get("/api/v1/sessions/" + fresh).json()["context"]["task"]["location"] is None
