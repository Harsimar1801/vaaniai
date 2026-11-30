import asyncio
import wave
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.provider import ProviderError
from app.config.settings import Settings
from app.conversation.context import Decision
from app.main import create_app
from app.speech.transcription import FRAME_BYTES, GroqWhisper, Recognition, wav_file


def test_wav_encoding():
    samples = bytearray(b"\x00\x20" * 320)
    with wav_file(samples) as file, wave.open(file, "rb") as wav:
        assert (wav.getframerate(), wav.getsampwidth(), wav.getnchannels()) == (16000, 2, 1)
        assert wav.readframes(320) == samples
    with pytest.raises(ProviderError):
        wav_file(bytearray())


@pytest.mark.parametrize("lang,hint,auto", [("en-IN","en",False), ("hi-IN","hi",False),
                         ("hinglish",None,False), ("ta-IN","ta",False), ("ta-IN",None,True)])
def test_whisper_multipart(lang, hint, auto):
    def mock(req):
        assert req.url.path == "/audio/transcriptions"
        assert b"whisper-large-v3-turbo" in req.content and b"RIFF" in req.content
        if hint:
            assert ('name="language"\r\n\r\n' + hint).encode() in req.content
        else:
            assert b'name="language"' not in req.content
        return httpx.Response(200, json={"text":"hello", "language":"english"})

    async def run():
        async with httpx.AsyncClient(base_url="https://stt.example", transport=httpx.MockTransport(mock)) as client:
            stt = GroqWhisper(Settings(postgres_password="test", groq_api_key="test"), client)
            result = await stt.transcribe(bytearray(FRAME_BYTES), lang, auto)
            assert result == Recognition(text="hello", detected_language="english")
    asyncio.run(run())


@pytest.mark.parametrize("status,body,code", [
    (401, {}, "invalid_api_key"), (429, {}, "provider_rate_limit"),
    (200, {"text":""}, "clarify"), (200, {}, "transcription_failed"),
    (200, {"text":"uncertain", "segments":[{"avg_logprob":-2, "no_speech_prob":0.9}]}, "clarify"),
])
def test_recognition_failure(status, body, code):
    async def run():
        async with httpx.AsyncClient(base_url="https://stt.example",
                transport=httpx.MockTransport(lambda _: httpx.Response(status, json=body))) as client:
            with pytest.raises(ProviderError) as err:
                await GroqWhisper(Settings(postgres_password="test", groq_api_key="test"), client).transcribe(
                    bytearray(FRAME_BYTES), "en-IN", False)
            assert err.value.code == code
    asyncio.run(run())


def test_voice_socket_uses_session_and_releases_audio():
    class STT:
        calls = []
        async def transcribe(self, segment, language, auto):
            self.calls.append((segment, language, auto))
            return Recognition(text="a spoken question", detected_language="tamil")

    class Assistant:
        async def classify(self, session, text):
            return Decision(kind="follow_up")
        async def stream(self, request):
            assert request.language == "ta-IN"
            yield "an answer"

    app = create_app(Settings(postgres_password="tests"))
    with TestClient(app) as client:
        app.state.stt, app.state.llm = STT(), Assistant()
        session_id = client.post("/api/v1/sessions").json()["session_id"]
        with client.websocket_connect("/ws/voice") as ws:
            ws.send_json({"type":"join", "session_id":session_id})
            assert ws.receive_json()["type"] == "session_started"
            for empty in (True, False):
                gid = str(uuid4())
                def command(kind):
                    ws.send_json({"type":kind, "generation_id":gid, "language":"hi-IN"})
                command("speech_started")
                assert ws.receive_json()["type"] == "speech_started"
                if not empty:
                    ws.send_bytes(b"\x00\x20" * 320)
                    assert ws.receive_json()["type"] == "audio_received"
                command("speech_ended")
                assert ws.receive_json()["type"] == "speech_ended"
                if empty:
                    assert ws.receive_json()["code"] == "empty_audio"
                    continue
                for kind in ["processing", "transcription", "ai_response", "ai_response"]:
                    event = ws.receive_json()
                    assert (event["type"], event["generation_id"]) == (kind, gid)
                assert event["final"]
                assert app.state.stt.calls == [(bytearray(), "hi-IN", True)]
                assert client.get("/api/v1/sessions/" + session_id).json()["transcript"][0]["content"] == "a spoken question"
                command("speaking")
                assert ws.receive_json()["type"] == "speaking"
                command("end")
                assert ws.receive_json()["type"] == "session_ended"
        assert client.get("/api/v1/sessions/" + session_id).status_code == 404
