"""Synthetic protocol simulation from the Exotel AgentStream wire examples."""
import asyncio
import base64
from contextlib import contextmanager
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.config.settings import Settings
from app.conversation.context import Decision, Task
from app.speech.transcription import Recognition
from app.telephony.exotel import create_ingress
from app.telephony.media import decode, Segments

SECRET = "synthetic-test-password-32-characters"
HEADERS = {"Authorization":"Basic "+base64.b64encode(("vaani:"+SECRET).encode()).decode()}
URL = "/ws/telephony/exotel"


@contextmanager
def client(**config):
    app = create_ingress(Settings(telephony_provider="exotel",exotel_ws_secret=SECRET,**config))
    with TestClient(app) as c:
        app.state.synthesize = AsyncMock(return_value=bytes(3200))
        yield c


def start(ws, rate=16000, encoding="audio/x-raw", bits="16"):
    sid = uuid4().hex
    ws.send_json({"event":"connected"})
    ws.send_json({"event":"start","sequence_number":"1","stream_sid":sid,"start":{
        "stream_sid":sid,"call_sid":"synthetic","account_sid":"fixture",
        "media_format":{"sample_rate":str(rate),"encoding":encoding,"bit_rate":bits}}})
    return sid


def speech(ws, sid, seq):
    for chunk in [b"\x00\x10"*1600]+[bytes(3200)]*6:
        ws.send_json({"event":"media","stream_sid":sid,"sequence_number":seq,
            "media":{"chunk":str(seq-1),"payload":base64.b64encode(chunk).decode(),"timestamp":str(seq*100)}})
        seq += 1
    return seq


def test_auth_limits_diagnostic_and_cleanup():
    with client() as c:
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect(URL): pass
        assert c.get("/docs").status_code==404 and c.get("/api/v1/profile").status_code==404
        sessions = c.app.state.sessions
        sessions.end = AsyncMock(wraps=sessions.end)
        with c.websocket_connect(URL,headers=HEADERS) as ws:
            sid=start(ws)
            assert len(decode(ws.receive_json()["media"]["payload"]))==3200
            assert ws.receive_json()["event"]=="mark"
            with pytest.raises(WebSocketDisconnect):
                with c.websocket_connect(URL,headers=HEADERS): pass
            seq=speech(ws,sid,2)
            ws.send_json({"event":"stop","stream_sid":sid,"sequence_number":seq})
            assert ws.receive()["type"]=="websocket.close"
        sessions.end.assert_awaited_once()


@pytest.mark.parametrize("rate",[8000,16000,24000])
def test_vad_resampling(rate):
    segmenter=Segments(rate,1)
    results=list(segmenter.push(b"\x00\x10"*(rate//4)+bytes(rate*2)))
    assert [e for e,_ in results]==["onset","utterance"]
    assert 6400<len(results[1][1])<=32000
    with pytest.raises(ValueError):decode("bad!")


def test_invalid_format_deadline_and_missing_credentials():
    with client(telephone_duration=1) as c:
        with c.websocket_connect(URL,headers=HEADERS) as ws:
            start(ws,44100)
            assert ws.receive()["code"]==1008
        with c.websocket_connect(URL,headers=HEADERS) as ws:
            assert ws.receive()["code"]==1008
    with client(exotel_mode="ai",groq_api_key="") as c:
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect(URL,headers=HEADERS): pass


def test_synthetic_multi_turn_shared_engine_and_barge_in():
    with client(exotel_mode="ai",groq_api_key="unused-fixture") as c:
        state=c.app.state
        state.stt.transcribe=AsyncMock(side_effect=[
            Recognition(text="repair this device",detected_language="english"),
            Recognition(text="reduce the budget",detected_language="hindi")])
        state.llm.classify=AsyncMock(side_effect=[
            Decision(kind="new_task",patch=Task(product_or_device="fixture",budget_inr=5000)),
            Decision(kind="modify",patch=Task(budget_inr=3000))])
        requests=[]
        async def stream(request):
            requests.append(request)
            yield "Synthetic reply"
        state.llm.stream=stream
        with c.websocket_connect(URL,headers=HEADERS) as ws:
            sid=start(ws)
            assert ws.receive_json()["event"]=="media"
            ws.receive_json()
            seq=2
            for _ in range(2):
                seq=speech(ws,sid,seq)
                assert ws.receive_json()["event"]=="clear"
                assert ws.receive_json()["event"]=="media"
                mark=ws.receive_json()
                ws.send_json({**mark,"sequence_number":seq})
                seq+=1
            assert requests[-1].language=="hi-IN"
            session=state.llm.classify.await_args.args[0]
            assert session.context.task.product_or_device=="fixture" and session.context.task.budget_inr==3000
            ws.send_json({"event":"stop","stream_sid":sid,"sequence_number":seq})
            assert ws.receive()["type"]=="websocket.close"


def test_interruption_discards_late_recognition_and_handles_provider_failure():
    import threading
    from app.ai.provider import ProviderError
    entered = threading.Event()
    calls = []
    async def recognize(audio, language, auto):
        calls.append(language)
        if len(calls)==1:
            entered.set()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                return Recognition(text="obsolete",detected_language="english")
        raise ProviderError("clarify","repeat")
    with client(exotel_mode="ai",groq_api_key="unused-fixture") as c:
        state=c.app.state
        state.stt.transcribe=recognize
        state.llm.classify=AsyncMock()
        with c.websocket_connect(URL,headers=HEADERS) as ws:
            sid=start(ws)
            ws.receive_json()
            ws.receive_json()
            seq=speech(ws,sid,2)
            assert ws.receive_json()["event"]=="clear"
            assert entered.wait(2)
            seq=speech(ws,sid,seq)
            assert ws.receive_json()["event"]=="clear"
            assert ws.receive_json()["event"]=="media"
            assert ws.receive_json()["event"]=="mark"
            state.llm.classify.assert_not_awaited()
            assert "repeat" in state.synthesize.await_args.args[0]
            ws.send_json({"event":"stop","sequence_number":seq,"stream_sid":sid})
            assert ws.receive()["type"]=="websocket.close"

@pytest.mark.parametrize("mode", ["diagnostic", "ai"])
def test_carrier_unrecognized_format_labels(mode):
    # Actual log retained only other/16000/other/missing. These two opaque
    # labels reproduce that shape without pretending to know the wire strings.
    with client(exotel_mode=mode, groq_api_key="fixture") as c:
        with c.websocket_connect(URL, headers=HEADERS) as ws:
            sid = start(ws, encoding="unclassified-fixture", bits="unclassified-fixture")
            if mode == "diagnostic":
                assert ws.receive_json()["event"] == "media"
                assert ws.receive_json()["event"] == "mark"
                ws.send_json({"event":"stop","stream_sid":sid,"sequence_number":2})
            else:
                assert ws.receive()["code"] == 1008


@pytest.mark.parametrize("encoding,bits,allowed", [
    (" PCM_S16LE ", "256 kbps", True), ("RAW/SLIN","16-bit",True),
    ("audio/x-raw",256000,True), ("pcm_s16le",128000,False),
    ("audio/x-mulaw",16,False), ("audio/l16",16,False), ("other","other",False)])
def test_pcm_width_and_throughput(encoding,bits,allowed):
    from app.telephony.exotel import supported_pcm
    assert supported_pcm({"encoding":encoding,"bit_rate":bits},16000) is allowed
