import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from pydantic import SecretStr
from app.telephony import neural


@pytest.mark.parametrize("language,voice",[("hi-IN","hi-IN-SwaraNeural"),("en-IN","en-IN-NeerjaNeural"),("ta-IN","ta-IN-PallaviNeural"),("hinglish","hi-IN-SwaraNeural")])
@pytest.mark.parametrize("status",[200,429])
def test_opt_in_speech_and_local_fallback(monkeypatch,status,language,voice):
    def respond(request):
        assert request.url.host=="centralindia.tts.speech.microsoft.com"
        assert request.headers["X-Microsoft-OutputFormat"]=="raw-16khz-16bit-mono-pcm"
        assert voice.encode() in request.content and b"A &amp; B" in request.content
        return httpx.Response(status,content=bytes(3200))
    client=httpx.AsyncClient(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(neural.httpx,"AsyncClient",lambda **kwargs:client)
    fallback=AsyncMock(return_value=b"local")
    monkeypatch.setattr(neural,"synthesize",fallback)
    cfg=SimpleNamespace(azure_speech_key=SecretStr("fixture"),azure_speech_region="centralindia")
    result=asyncio.run(neural.telephone_voice(cfg)("A & B",language,16000))
    assert result==(bytes(3200) if status==200 else b"local")
    assert fallback.await_count==int(status!=200)
