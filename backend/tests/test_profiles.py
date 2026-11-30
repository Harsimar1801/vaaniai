import asyncio
import os

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.personalization.commands import parse_command
from app.personalization.profile import TOPICS
from app.telephony.identity import CallerMetadata, verified_profile_identifier

URL = "/api/v1/profile"
HEADERS = {"X-Vaani-Profile":"1"}


@pytest.mark.skipif(os.getenv("RUN_CONNECTIVITY_TESTS") != "1", reason="requires migrated PostgreSQL and Redis")
def test_profile_lifecycle_and_isolation():
    with TestClient(create_app(), base_url="https://testserver", headers=HEADERS) as client:
        guest = client.post("/api/v1/sessions",json={}).json()
        assert client.get(URL).json()["profile"] is None
        assert not client.cookies
        assert client.post(URL,json={"name":"Fixture", "consent":False}).status_code == 422
        assert client.post(URL,json={"name":"Fixture"}).status_code == 422
        assert client.post(URL,json={"consent":True, "transcript":"forbidden"}).status_code == 422
        assert client.post(URL,json={"consent":True,"keywords":["unapproved"]}).status_code == 422
        assert client.post(URL,json={"consent":True,"keywords":TOPICS[:21]}).status_code == 422
        response = client.post(URL,json={"consent":True, "language":"hi-IN", "locality":"Chennai","keywords":TOPICS[:20]})
        assert response.is_success
        assert all(flag in response.headers["set-cookie"].lower() for flag in ("httponly","secure","samesite=strict"))
        stamp = response.json()["updated_at"]
        try:
            body = {"consent":True,"revision":stamp,"language":"hi-IN","keywords":TOPICS[:19]}
            assert client.post(URL,json=body,headers={"Origin":"https://untrusted.example"}).status_code == 403
            assert client.post(URL,json=body,headers={"X-Vaani-Profile":"0"}).status_code == 403
            saved = client.post(URL,json=body).json()
            assert saved["locality"] is None and len(saved["keywords"]) == 19
            assert client.post(URL,json=body).status_code == 409
            assert client.request("DELETE",URL,json={"confirm":False,"revision":saved["updated_at"]}).status_code == 422
            with TestClient(create_app(),base_url="https://testserver",headers=HEADERS) as stranger:
                assert stranger.get(URL).json()["profile"] is None
                assert stranger.post(URL,json=body).status_code == 409
                assert stranger.request("DELETE",URL,json={"confirm":True,"revision":saved["updated_at"]}).status_code == 401
            client.delete("/api/v1/sessions/"+guest["session_id"])
            assert client.get("/api/v1/sessions/"+guest["session_id"]).status_code == 404
            fresh = client.post("/api/v1/sessions",json={"language":"hi-IN"}).json()
            assert fresh["session_id"] != guest["session_id"] and fresh["transcript"] == []
            assert fresh["context"]["location"]["current"] is None and not fresh["context"]["results"]
            client.delete("/api/v1/sessions/"+fresh["session_id"])
        finally:
            profile = client.get(URL).json()["profile"]
            assert client.request("DELETE",URL,json={"confirm":True,"revision":profile["updated_at"]}).status_code == 204
        assert client.get(URL).json()["profile"] is None and not client.cookies


@pytest.mark.parametrize(("utterance","action"), [
    ("Remember my preferred language is Hindi.", "language"), ("Save Chennai as my preferred locality.", "locality"),
    ("What do you remember about me?", "view"), ("Remove that preference.", "remove"),
    ("Delete my profile.", "delete"), ("Disable personalization.", "disable")])
def test_explicit_voice_commands(utterance, action):
    assert parse_command(utterance).action == action
    assert parse_command("Someone said: "+utterance) is None


def test_authenticated_phone_and_verification_are_required():
    class Adapter:
        verified = False
        async def authenticate(self, payload, signature):
            if signature != "test signature":
                raise PermissionError()
            return CallerMetadata("+12025550123", self.verified)
    adapter = Adapter()
    def identify(signature):
        return asyncio.run(verified_profile_identifier(adapter,b"fixture",signature,b"x"*32))
    with pytest.raises(PermissionError):
        identify("unverified carrier")
    with pytest.raises(PermissionError):
        identify("test signature")
    adapter.verified = True
    assert len(identify("test signature")) == 64
    assert identify("test signature") == identify("test signature")


def test_voice_proposal_is_ephemeral_and_does_not_write_a_profile():
    from uuid import uuid4
    from unittest.mock import AsyncMock
    from app.speech.transcription import Recognition

    with TestClient(create_app()) as client:
        client.app.state.stt = AsyncMock()
        client.app.state.stt.transcribe.return_value = Recognition(text="Remember my preferred language is Hindi.")
        sid = client.post("/api/v1/sessions", json={}).json()["session_id"]
        gid = str(uuid4())
        with client.websocket_connect("/ws/voice") as ws:
            ws.send_json({"type":"join","session_id":sid})
            assert ws.receive_json()["type"] == "session_started"
            ws.send_json({"type":"speech_started","generation_id":gid})
            assert ws.receive_json()["type"] == "speech_started"
            ws.send_bytes(bytes(640))
            assert ws.receive_json()["type"] == "audio_received"
            ws.send_json({"type":"speech_ended","generation_id":gid})
            for kind in ("speech_ended","processing","transcription","profile","ai_response","ai_response"):
                event = ws.receive_json()
                assert event["type"] == kind
                if kind == "profile":
                    assert event["profile_command"] == {"action":"language","value":"hi-IN"}
            ws.send_json({"type":"end","generation_id":gid})
            assert ws.receive_json()["type"] == "session_ended"
        assert client.get("/api/v1/sessions/"+sid).status_code == 404
        assert client.get(URL,headers=HEADERS).json()["profile"] is None


def test_session_end_cancels_pending_local_turn():
    from app.conversation.store import Sessions
    from app.config.settings import Settings
    from redis.asyncio import Redis

    async def run():
        config = Settings(postgres_password="tests")
        async with Redis(host=config.redis_host) as redis:
            store = Sessions(redis, config)
            session = await store.create("en-IN")
            started = asyncio.Event()
            async def work():
                async with store.turn(session.session_id):
                    started.set()
                    await asyncio.Future()
            task = asyncio.create_task(work())
            await asyncio.wait_for(started.wait(), 2)
            await store.end(session.session_id)
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(task, 2)
            assert not store.cleanup
    asyncio.run(run())
