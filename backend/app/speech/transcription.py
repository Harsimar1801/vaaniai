import asyncio
import io
import wave
from abc import ABC, abstractmethod

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.ai.provider import ProviderError
from app.ai.groq import GroqProvider
from app.config.settings import Settings
from app.schemas.chat import Language

RATE = 16000
FRAME_BYTES = 640
MAX_PCM = RATE * 2 * 20


def wav_file(pcm: bytearray):
    if not pcm or len(pcm) % 2 or len(pcm) > MAX_PCM:
        raise ProviderError("invalid_audio", "Please repeat your question in a shorter phrase.")
    file = io.BytesIO()
    with wave.open(file, "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        wav.writeframes(pcm)
    file.seek(0)
    return file


class Recognition(BaseModel):
    text: str
    detected_language: str | None = None


class STTProvider(ABC):
    @abstractmethod
    async def transcribe(self, pcm: bytearray, language: Language, auto_detect: bool, *, prompt: str | None = None) -> Recognition:
        """Transcribe one completed mono PCM16 segment."""


class Segment(BaseModel):
    avg_logprob: float | None = None
    no_speech_prob: float | None = None


class Transcript(BaseModel):
    text: str
    language: str | None = None
    segments: list[Segment] = Field(default_factory=list)


class GroqWhisper(STTProvider):
    def __init__(self, settings: Settings, client: httpx.AsyncClient):
        self.settings = settings
        self.client = client

    async def transcribe(self, pcm, language, auto_detect, *, prompt=None):
        key = self.settings.groq_api_key.get_secret_value().strip()
        if not key:
            raise ProviderError("missing_api_key", "Voice requires GROQ_API_KEY on the server.")
        model = self.settings.groq_stt_model
        if model not in {"whisper-large-v3-turbo", "whisper-large-v3"}:
            raise ProviderError("unsupported_model", "Configure a verified Groq Whisper model.")
        fields = {"model": model, "response_format": "verbose_json"}
        if prompt:
            fields["prompt"] = prompt
        if not auto_detect and language != "hinglish":
            fields["language"] = language.split("-")[0]
        try:
            with wav_file(pcm) as file:
                async with asyncio.timeout(self.settings.groq_timeout_seconds):
                    response = await self.client.post("audio/transcriptions", data=fields,
                        files={"file": ("turn.wav", file, "audio/wav")}, headers={"Authorization": f"Bearer {key}"})
            GroqProvider.check_response(response)
            result = Transcript.model_validate_json(response.content)
        except (TimeoutError, httpx.TimeoutException) as exc:
            raise ProviderError("timeout", "Speech recognition timed out. Please try again.") from exc
        except (httpx.HTTPError, ValidationError) as exc:
            raise ProviderError("transcription_failed", "Speech recognition is unavailable. Try typing.") from exc
        text = result.text.strip()
        unclear = any(s.avg_logprob is not None and s.avg_logprob < -1 and
                      s.no_speech_prob is not None and s.no_speech_prob > 0.6 for s in result.segments)
        if not text or unclear:
            raise ProviderError("clarify", "I couldn't hear that clearly. Please repeat or type your question.")
        if len(text) > 2000:
            raise ProviderError("input_too_large", "Please split your question into shorter phrases.")
        return Recognition(text=text, detected_language=result.language)
