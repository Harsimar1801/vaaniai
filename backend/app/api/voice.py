import asyncio
from contextlib import aclosing, asynccontextmanager, suppress
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import Field, ValidationError
from redis.exceptions import RedisError

from app.orchestration.interruption import GenerationOwner
from app.search.source import Source
from app.ai.provider import ProviderError
from app.api.chat import COUNT, events
from app.schemas.chat import ChatRequest, Envelope, Language, Message
from app.speech.transcription import FRAME_BYTES, MAX_PCM

router = APIRouter()


class Join(Envelope):
    type: Literal["join"]
    session_id: UUID


class Control(Envelope):
    type: Literal["speech_started", "speech_ended", "cancel", "speaking", "end"]
    generation_id: UUID
    language: Language = "en-IN"
    auto_detect: bool = True
    result_snapshot_id: UUID | None = None
    version: int = Field(default=0, ge=0)
    previous_generation: UUID | None = None
    played_chars: int = Field(default=0, ge=0, le=100000)


class VoiceEvent(Envelope):
    sources: list[Source] | None = None
    profile_command: dict[str, str | None] | None = None
    type: Literal["profile", "session_started", "audio_received", "speech_started", "speech_ended", "transcription",
                  "processing", "searching", "verifying", "sources", "ai_response", "speaking", "error", "session_ended"]
    generation_id: UUID
    text: str | None = None
    code: str | None = None
    final: bool | None = None
    language: Language | None = None


@router.websocket("/ws/voice")
async def voice(socket: WebSocket):
    state = socket.app.state
    origin = socket.headers.get("origin")
    if origin and origin not in state.origins:
        await socket.close(code=1008)
        return
    await socket.accept()
    gen = uuid4()
    pcm = bytearray()
    capture: Control | None = None
    capture_deadline = 0.0
    loop = asyncio.get_running_loop()
    owner = GenerationOwner()
    version = 0
    unsubscribe = None

    def clear_capture():
        nonlocal capture
        capture = None
        pcm.clear()
        owner.invalidate()

    async def send(kind, generation, **fields):
        event = VoiceEvent(type=kind, generation_id=generation, **fields)
        await socket.send_text(event.model_dump_json(exclude_none=True))

    async def stop():
        old_token = owner.invalidate()
        if old_token:
            await state.sessions.release(session_id, old_token)

    async def respond(segment, turn, token):
        generation = turn.generation_id
        try:
            await state.sessions.get(session_id)
            count, _ = await state.connections.redis.eval(COUNT, 1, f"voice:quota:{session_id}")
            if count > 8:
                raise ProviderError("session_rate_limit", "Speech recognition limit reached. Try again in a minute.")
            await send("processing", generation)
            try:
                recognition = await owner.result(token, state.stt.transcribe(segment, turn.language, turn.auto_detect))
            finally:
                segment.clear()
            if owner.token != token:
                return
            text = recognition.text
            language = turn.language
            if turn.auto_detect and language != "hinglish":
                locales = {"english": "en-IN", "en": "en-IN", "hindi": "hi-IN", "hi": "hi-IN",
                           "tamil": "ta-IN", "ta": "ta-IN"}
                language = locales.get((recognition.detected_language or "").lower(), language)
            await send("transcription", generation, text=text, language=language)
            if owner.token != token:
                return
            request = ChatRequest(session_id=session_id, request_id=uuid4(), generation_id=generation,
                                  result_snapshot_id=turn.result_snapshot_id,
                                  previous_generation=turn.previous_generation, played_chars=turn.played_chars,
                                  voice_reply=True, language=language, messages=[Message(role="user", content=text)])
            @asynccontextmanager
            async def progress(name):
                phase = {"business_search":"searching", "retry_source":"searching", "live_search":"searching",
                         "verification":"verifying"}.get(name)
                if phase and owner.token == token:
                    await send(phase, generation)
                yield

            async with aclosing(events(state, request, token, location_source="spoken", stage=progress)) as stream:
                async for event in stream:
                    if owner.token != token:
                        return
                    if event.type == "profile":
                        await send("profile", generation, profile_command=event.profile_command)
                    elif event.type == "sources":
                        await send("sources", generation, sources=event.sources, code=event.code)
                    elif event.type == "delta":
                        await send("ai_response", generation, text=event.text, final=False)
                    elif event.type == "done":
                        await send("ai_response", generation, final=True)
                    elif event.type == "error":
                        await send("error", generation, code=event.code, text=event.message)
        except ProviderError as exc:
            if owner.token != token:
                return
            await send("error", generation, code=exc.code, text=str(exc))
        except RedisError:
            if owner.token != token:
                return
            await send("error", generation, code="storage_unavailable", text="Temporary session storage is unavailable.")
        except (WebSocketDisconnect, OSError):
            pass
        finally:
            segment.clear()

    try:
        async with asyncio.timeout(10):
            join = Join.model_validate_json(await socket.receive_text())
        session_id = join.session_id
        unsubscribe = state.sessions.on_end(session_id, clear_capture)
        await state.sessions.get(session_id)
        await send("session_started", gen)
        while True:
            timeout = min(120, capture_deadline - loop.time()) if capture else 120
            async with asyncio.timeout(timeout):
                frame = await socket.receive()
            if frame["type"] == "websocket.disconnect":
                break
            data = frame.get("bytes")
            if data is not None:
                if capture is None or len(data) != FRAME_BYTES or len(pcm) + len(data) > MAX_PCM:
                    raise ProviderError("invalid_audio", "Invalid or oversized audio segment.")
                pcm.extend(data)
                if len(pcm) == FRAME_BYTES:
                    await send("audio_received", gen)
                continue
            cmd = Control.model_validate_json(frame.get("text") or "")
            if cmd.type == "end":
                await stop()
                await state.sessions.end(session_id)
                await send("session_ended", cmd.generation_id)
                break
            if cmd.type == "speech_started":
                if version and cmd.version <= version:
                    raise ProviderError("stale_turn", "Reconnect to start a new voice turn.")
                version = cmd.version
                await stop()
                if len(owner.retired) >= 8:
                    raise ProviderError("busy", "Reconnect after interrupted tasks finish.")
                pcm.clear()
                await state.sessions.get(session_id)
                gen = cmd.generation_id
                capture = cmd
                capture_deadline = loop.time() + 25
                await send("speech_started", gen)
            elif cmd.generation_id == gen:
                if cmd.type == "speech_ended" and capture:
                    await send("speech_ended", gen)
                    if pcm:
                        owner.start(lambda token: respond(pcm, capture, token))
                        pcm = bytearray()
                    else:
                        await send("error", gen, code="empty_audio", text="No audio received. Please repeat.")
                    capture = None
                elif cmd.type == "cancel":
                    await stop()
                    pcm.clear()
                    capture = None
                elif cmd.type == "speaking":
                    await send("speaking", gen)
    except ProviderError as exc:
        await send("error", gen, code=exc.code, text=str(exc))
    except RedisError:
        await send("error", gen, code="storage_unavailable", text="Temporary session storage is unavailable.")
    except (ValidationError, KeyError):
        await send("error", gen, code="invalid_frame", text="Invalid voice control message.")
    except (WebSocketDisconnect, OSError, TimeoutError):
        pass
    finally:
        if unsubscribe:
            unsubscribe()
        pcm.clear()
        await stop()
        with suppress(RuntimeError, OSError, WebSocketDisconnect):
            await socket.close()
