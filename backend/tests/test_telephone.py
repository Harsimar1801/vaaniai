"""Offline contract examples; this signature and wire format belong only to the fixture."""
import hashlib
import hmac
import json
import wave

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.speech.transcription import wav_file
from app.telephony.provider import CallState, CarrierEvent


class FixtureCarrier:
    secret = b"synthetic-fixture-only"

    def __init__(self):
        self.seen = set()

    def sign(self, url, body):
        return hmac.new(self.secret, url.encode() + b"\n" + body, hashlib.sha256).hexdigest()

    async def verify_event(self, *, url, headers, body):
        if not hmac.compare_digest(self.sign(url, body), headers.get("signature", "")):
            raise PermissionError("Invalid fixture signature")
        data = json.loads(body)
        if data["id"] in self.seen or abs(1000 - data["time"]) > 30:
            raise PermissionError("Stale fixture")
        self.seen.add(data["id"])
        return CarrierEvent(data["id"], "synthetic-call", CallState(data["state"]))


def test_fixture_event_lifecycle_and_audio_boundary():
    with TestClient(create_app()) as client:
        store = client.app.state.sessions
        carrier = FixtureCarrier()
        url = "https://fixture.invalid/incoming"

        async def run():
            async def event(body, signature):
                return await carrier.verify_event(url=url, headers={"signature":signature}, body=body)

            incoming = b'{"id":"one","state":"incoming","time":1000}'
            signed = carrier.sign(url, incoming)
            with pytest.raises(PermissionError):
                await event(incoming, "invalid")
            stale = b'{"id":"old","state":"incoming","time":900}'
            with pytest.raises(PermissionError):
                await event(stale, carrier.sign(url, stale))
            accepted = await event(incoming, signed)
            assert accepted.state == CallState.INCOMING and accepted.caller is None
            with pytest.raises(PermissionError):
                await event(incoming, signed)
            session = await store.create("en-IN")
            try:
                assert not session.transcript and session.context.location.current is None
                with wav_file(bytearray(b"\x00\x01" * 320)) as audio, wave.open(audio) as reader:
                    assert (reader.getframerate(), reader.getnchannels(), reader.getsampwidth()) == (16000, 1, 2)
                    assert reader.readframes(320) == b"\x00\x01" * 320
                disconnect = b'{"id":"two","state":"disconnected","time":1001}'
                assert (await event(disconnect, carrier.sign(url, disconnect))).state == CallState.DISCONNECTED
            finally:
                await store.end(session.session_id)
            return session.session_id
        sid = client.portal.call(run)
        assert client.get(f"/api/v1/sessions/{sid}").status_code == 404


def test_carrier_activation_and_bridge_are_unavailable(monkeypatch):
    monkeypatch.setenv("TELEPHONY_PROVIDER", "fixture")
    monkeypatch.setenv("TELEPHONY_NUMBER", "+12025550123")
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/telephony/status").json() == {
            "state":"disabled", "provider":None, "incoming":False, "bridging":False,
            "outbound_enquiries":False, "reason":"no_authorized_carrier"}
        paths = client.get("/openapi.json").json()["paths"]
        assert [p for p in paths if "/telephony" in p] == ["/api/v1/telephony/status"]
        assert client.post("/api/v1/telephony/incoming").status_code == 404
        sid = client.post("/api/v1/sessions",json={}).json()["session_id"]
        try:
            url = f"/api/v1/sessions/{sid}/connections"
            assert client.post(url,json={"method":"pstn","snapshot":sid,"business_id":"fixture"}).status_code == 422
        finally:
            client.delete(f"/api/v1/sessions/{sid}")


@pytest.mark.parametrize("outcome", ["busy","unanswered","invalid_destination","failed"])
def test_signed_fixture_reports_unsuccessful_leg(outcome):
    import asyncio
    carrier = FixtureCarrier()
    body = json.dumps({"id":"fixture-leg-event","state":outcome,"time":1000}).encode()
    event = asyncio.run(carrier.verify_event(url="fixture",headers={"signature":carrier.sign("fixture",body)},body=body))
    assert event.state.value == outcome and event.state != CallState.CONNECTED
