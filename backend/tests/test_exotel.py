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
        ended = sessions.end.await_args.args[0]
        assert c.portal.call(sessions.redis.exists, f"call:{ended}", f"call:{ended}:lock") == 0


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
    with pytest.raises(ValueError, match="Groq credentials"):
        with client(exotel_mode="ai",groq_api_key=""): pass


@pytest.mark.parametrize("encoding,bits", [("audio/x-raw","16"), ("base64","128kbps")])
def test_synthetic_multi_turn_shared_engine_and_barge_in(encoding,bits):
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
            sid=start(ws,encoding=encoding,bits=bits)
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
        calls.append(len(audio))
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
            assert calls[1] > calls[0]  # interrupted Whisper audio was included in the replacement turn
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
    ("base64","128kbps",True), ("base64","8",False), ("audio/x-mulaw",16,False), ("audio/l16",16,False), ("other","other",False)])
def test_pcm_width_and_throughput(encoding,bits,allowed):
    from app.telephony.exotel import supported_pcm
    assert supported_pcm({"encoding":encoding,"bit_rate":bits},16000) is allowed


def test_short_inbound_frames_during_greeting():
    import threading
    waiting = threading.Event()
    with client(exotel_mode="ai", groq_api_key="fixture") as c:
        async def delayed_voice(*args):
            waiting.set()
            await asyncio.sleep(0.15)
            return bytes(3200)
        c.app.state.synthesize = delayed_voice
        with c.websocket_connect(URL,headers=HEADERS) as ws:
            sid = start(ws,encoding="base64",bits="128kbps")
            assert waiting.wait(2)
            for i,size in enumerate([1600, 642, 3200]):
                ws.send_json({"event":"media","stream_sid":sid,"sequence_number":2+i,
                    "media":{"chunk":i,"payload":base64.b64encode(bytes(size)).decode()}})
            assert ws.receive_json()["event"]=="media"
            assert ws.receive_json()["event"]=="mark"
            ws.send_json({"event":"stop","stream_sid":sid,"sequence_number":5})
            assert ws.receive()["type"]=="websocket.close"


def test_tts_failure_keeps_call_available_for_next_turn():
    with client(exotel_mode="ai", groq_api_key="fixture") as c:
        state=c.app.state
        state.synthesize=AsyncMock(side_effect=[ValueError("fixture"),bytes(3200)])
        state.stt.transcribe=AsyncMock(return_value=Recognition(text="switch to Hindi"))
        with c.websocket_connect(URL,headers=HEADERS) as ws:
            sid=start(ws)
            seq=speech(ws,sid,2)
            assert ws.receive_json()["event"]=="clear"
            assert ws.receive_json()["event"]=="media"
            assert ws.receive_json()["event"]=="mark"
            ws.send_json({"event":"stop","stream_sid":sid,"sequence_number":seq})


def test_missing_sequence_after_greeting_keeps_ai_call_open():
    with client(exotel_mode="ai",groq_api_key="fixture") as c:
        state = c.app.state
        state.stt.transcribe = AsyncMock(return_value=Recognition(text="switch to Hindi"))
        with c.websocket_connect(URL,headers=HEADERS) as ws:
            sid = start(ws,encoding="base64",bits="128kbps")
            assert ws.receive_json()["event"] == "media"
            mark = ws.receive_json()
            assert mark["event"] == "mark"
            ws.send_json(mark)
            ws.send_json({"stream_sid":sid,"event":"media"})
            seq = speech(ws,sid,2)
            assert ws.receive_json()["event"] == "clear"
            assert ws.receive_json()["event"] == "media"
            assert ws.receive_json()["event"] == "mark"
            state.stt.transcribe.assert_awaited_once()
            ws.send_json({"event":"stop","stream_sid":sid,"sequence_number":seq-1})
            ws.send_json({"event":"stop","stream_sid":sid,"sequence_number":seq})
            assert ws.receive()["code"] == 1000


def test_spoken_hindi_selection_hints_next_transcription():
    with client(exotel_mode="ai",groq_api_key="fixture") as c:
        state = c.app.state
        state.stt.transcribe = AsyncMock(side_effect=[
            Recognition(text="हिंदी में बोलिए",detected_language="hindi"),
            Recognition(text="मुझे एंबुलेंस चाहिए",detected_language="hindi")])
        state.llm.classify = AsyncMock()
        with c.websocket_connect(URL,headers=HEADERS) as ws:
            sid=start(ws)
            ws.receive_json(); ws.receive_json()
            seq=speech(ws,sid,2)
            ws.receive_json(); ws.receive_json(); ws.receive_json()
            seq=speech(ws,sid,seq)
            for i in range(2):
                ws.send_json({"event":"media","stream_sid":sid,"sequence_number":seq,
                             "media":{"chunk":seq-1,"payload":base64.b64encode(bytes(3200)).decode()}})
                seq+=1
            ws.receive_json(); ws.receive_json(); ws.receive_json()
            assert state.stt.transcribe.await_args.args[1:] == ("hi-IN",False)
            reply,lang,_ = state.synthesize.await_args.args
            assert lang=="hi-IN" and "112" in reply
            state.llm.classify.assert_not_awaited()
            ws.send_json({"event":"stop","stream_sid":sid,"sequence_number":seq})


def test_slow_search_acknowledged_without_expiring_active_turn(monkeypatch):
    monkeypatch.setattr("app.telephony.exotel.PROGRESS_REMINDER", 0.4)
    from app.ai.provider import ProviderError
    import threading

    release = threading.Event()
    async def delayed_search(query):
        while not release.is_set():
            await asyncio.sleep(0.02)
        raise ProviderError("timeout", "Synthetic provider timeout")

    with client(exotel_mode="ai", groq_api_key="fixture", telephone_idle=1) as c:
        state = c.app.state
        state.stt.transcribe = AsyncMock(side_effect=[
            Recognition(text="what is the news?", detected_language="english"),
            Recognition(text="switch to Hindi")])
        state.llm.classify = AsyncMock(return_value=Decision(kind="new_task", retrieval="unsupported_live"))
        state.web_search = AsyncMock()
        state.web_search.search.side_effect = delayed_search
        with c.websocket_connect(URL, headers=HEADERS) as ws:
            sid = start(ws)
            ws.receive_json(); ws.receive_json()
            seq = speech(ws, sid, 2)
            assert ws.receive_json()["event"] == "clear"
            try:
                assert ws.receive_json()["event"] == "media"
                assert state.synthesize.await_args.args[0] == "Let me look that up for you."
                first_mark = ws.receive_json()
                assert first_mark["event"] == "mark"
                ws.send_json(first_mark)
                assert ws.receive_json()["event"] == "media"
                assert "still checking" in state.synthesize.await_args.args[0]
                mark = ws.receive_json()
                ws.send_json(mark)
            finally:
                release.set()
            assert ws.receive_json()["event"] == "media"
            assert ws.receive_json()["event"] == "mark"
            seq = speech(ws, sid, seq)
            assert ws.receive_json()["event"] == "clear"
            assert ws.receive_json()["event"] == "media"
            assert state.synthesize.await_args.args[1] == "hi-IN"
            ws.send_json({"event":"stop", "stream_sid":sid, "sequence_number":seq})


def test_silence_and_quiet_background_do_not_cancel_greeting():
    with client(exotel_mode="ai", groq_api_key="fixture", telephone_idle=1) as c:
        c.app.state.stt.transcribe = AsyncMock()
        with c.websocket_connect(URL, headers=HEADERS) as ws:
            sid = start(ws)
            for n, pcm in enumerate([bytes(3200), bytes([32, 0])*1600], 2):
                ws.send_json({"event":"media","stream_sid":sid,"sequence_number":n,
                              "media":{"chunk":n,"payload":base64.b64encode(pcm).decode()}})
            assert ws.receive_json()["event"] == "media"
            assert ws.receive_json()["event"] == "mark"
            assert ws.receive()["code"] == 1008
            c.app.state.stt.transcribe.assert_not_awaited()


def test_low_level_telephone_band_speech_and_playback_leakage():
    import math
    import struct
    from app.telephony.media import PlaybackReference
    # Controlled narrow-band voiced signal at ~170 RMS, well under the old
    # fixed 550 gate. Deliberately fragment its 20 ms analysis windows.
    voiced = b"".join(struct.pack("<h", round(200*math.sin(i*.15)+120*math.sin(i*.37)))
                      for i in range(4800))
    assert len(voiced) == 9600
    vad = Segments(16000, 10)
    stream = bytes(3200) + voiced + bytes(25600)
    events = []
    for offset in range(0,len(stream),642):
        events.extend(kind for kind,_ in vad.push(stream[offset:offset+642]))
    assert events == ["onset","utterance"]
    reference = PlaybackReference(16000)
    reference.remember(voiced)
    detector = Segments(16000, 10)
    assert not list(detector.push(voiced,playback=reference))
    assert detector.echo == 15


def test_burst_tolerance_preserves_sustained_event_and_byte_limits():
    from app.telephony.media import TrafficBudget
    budget = TrafficBudget(16000,0)
    for _ in range(150):  # three seconds of 20 ms packets arriving together
        budget.charge(0)
        budget.charge(0,640)
    for tick in range(1,201):
        budget.charge(tick/50)
        budget.charge(tick/50,640)
    with pytest.raises(ValueError, match="frame limit"):
        for _ in range(301):
            budget.charge(4)
    budget = TrafficBudget(16000,0)
    budget.charge(0,100000)
    with pytest.raises(ValueError, match="frame limit"):
        budget.charge(0,100000)


def test_phone_location_retry_preserves_hospital_intent_until_confirmed():
    from app.location.models import Coordinates, Place, SpokenPlace
    from app.conversation.context import Business

    with client(exotel_mode="ai", groq_api_key="fixture") as c:
        state = c.app.state
        state.stt.transcribe = AsyncMock(side_effect=[
            Recognition(text="a hospital near me", detected_language="english"),
            Recognition(text="काटपाड़ी", detected_language="hindi"),
            Recognition(text="Velur district"),
            Recognition(text="हाँ", detected_language="hindi"),
        ])
        state.llm.classify = AsyncMock(return_value=Decision(
            kind="new_task", retrieval="business", patch=Task(business_category="hospital", budget_inr=5000)))
        state.llm.spoken_place = AsyncMock(side_effect=[
            SpokenPlace(kind="place", query="काटपाड़ी"),
            SpokenPlace(kind="place", query="Kaatpaadi, Velur", alternate="Katpadi, Vellore"),
        ])
        point = Coordinates(latitude=12.97, longitude=79.14)
        place = Place(display_name="Katpadi, Vellore, Tamil Nadu, India", coordinates=point)
        state.geocoder = AsyncMock()
        other = place.model_copy(update={"display_name":"Katpadi, Udupi, Karnataka, India"})
        state.geocoder.search_india.side_effect = [[], [], [other, place]]
        state.business_providers = [AsyncMock()]
        search = state.business_providers[0].search
        search.return_value = [Business(name="Fixture Hospital", business_id="fixture", category="hospital",
                                        sources=["https://example.com"])]
        with c.websocket_connect(URL, headers=HEADERS) as ws:
            sid = start(ws)
            ws.receive_json(); ws.receive_json()
            seq = 2
            for expected in ("A city", "just the locality", "Did you mean Katpadi", "Fixture Hospital"):
                seq = speech(ws,sid,seq)
                assert ws.receive_json()["event"] == "clear"
                while True:
                    frame = ws.receive_json()
                    if frame["event"] == "mark":
                        ws.send_json(frame)
                        if not frame["mark"]["name"].startswith("progress-"):
                            break
                assert expected in state.synthesize.await_args.args[0]
                assert search.await_count == int(expected == "Fixture Hospital")
            assert state.llm.classify.await_count == 1
            assert state.llm.spoken_place.await_args.args == ("Velur district", "काटपाड़ी")
            assert "prompt" not in state.stt.transcribe.await_args_list[0].kwargs
            assert all(call.kwargs["prompt"] for call in state.stt.transcribe.await_args_list[1:])
            search.assert_awaited_once_with("hospital", point, 5)
            ws.send_json({"event":"stop","stream_sid":sid,"sequence_number":seq})


def test_phone_interrupt_cancels_obsolete_location_lookup():
    import threading
    from app.location.models import Coordinates, Place, SpokenPlace

    entered, cancelled = threading.Event(), threading.Event()
    old = Place(display_name="Katpadi, Udupi, Karnataka, India", coordinates=Coordinates(latitude=13.3, longitude=74.7))
    new = Place(display_name="Katpadi, Vellore, Tamil Nadu, India", coordinates=Coordinates(latitude=12.97, longitude=79.14))

    async def geocode(query):
        if query == "Katpadi":
            entered.set()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                cancelled.set()
                return [old]
        return [new]

    with client(exotel_mode="ai", groq_api_key="fixture") as c:
        state = c.app.state
        state.stt.transcribe = AsyncMock(side_effect=[
            Recognition(text="a hospital near me"), Recognition(text="Katpadi"),
            Recognition(text="Katpadi, Vellore"),
        ])
        state.llm.classify = AsyncMock(return_value=Decision(
            kind="new_task", retrieval="business", patch=Task(business_category="hospital")))
        state.llm.spoken_place = AsyncMock(side_effect=[
            SpokenPlace(kind="place", query="Katpadi"),
            SpokenPlace(kind="place", query="Katpadi, Vellore"),
        ])
        state.geocoder = AsyncMock()
        state.geocoder.search_india.side_effect = geocode
        with c.websocket_connect(URL, headers=HEADERS) as ws:
            sid = start(ws)
            ws.receive_json(); ws.receive_json()
            seq = speech(ws,sid,2)
            assert [ws.receive_json()["event"] for _ in range(3)] == ["clear","media","mark"]
            seq = speech(ws,sid,seq)
            assert ws.receive_json()["event"] == "clear" and entered.wait(2)
            seq = speech(ws,sid,seq)
            assert [ws.receive_json()["event"] for _ in range(3)] == ["clear","media","mark"]
            assert cancelled.is_set()
            prompts = [call.args[0] for call in state.synthesize.await_args_list]
            assert all("Udupi" not in prompt for prompt in prompts)
            assert "Katpadi, Vellore" in prompts[-1]
            ws.send_json({"event":"stop","stream_sid":sid,"sequence_number":seq})


@pytest.mark.parametrize("text", ["Thanks, which one is nearer?", "What does thank you mean?", "धन्यवाद, अस्पताल कहाँ है?"])
def test_questions_with_gratitude_reach_router(text):
    from app.telephony.progress import gratitude, generic_closing
    assert not gratitude(text)
    assert gratitude("Shukriya!") and gratitude("Thank you.")
    assert generic_closing("You’re welcome. Any more questions?")
    assert not generic_closing("It is in Chennai.")


def test_progress_synthesis_does_not_hold_final_answer():
    from app.telephony.exotel import Call
    from types import SimpleNamespace

    async def run():
        started, stopped = asyncio.Event(), asyncio.Event()
        async def delayed_speech(token, text, **kwargs):
            started.set()
            try:
                await asyncio.Future()
            finally:
                stopped.set()
        socket = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace()))
        call = Call(socket, SimpleNamespace(session_id=uuid4(), language="hi-IN"), "fixture", 16000)
        call.owner.token = "turn"
        call.say = delayed_speech
        async with asyncio.timeout(2):
            async with call.stage("business_search", "turn"):
                await started.wait()
            assert stopped.is_set()
    asyncio.run(run())
