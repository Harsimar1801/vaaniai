import asyncio
import json
from contextlib import aclosing, suppress
from uuid import uuid4

from fastapi import APIRouter, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import ValidationError
from redis.exceptions import RedisError

from app.api.profile import browser_token
from app.personalization.profile import describe
from app.personalization.commands import parse_command
from app.search.discovery import discover
from app.search.answers import retrieve
from app.ai.provider import ProviderError
from app.schemas.chat import Cancel, ChatEvent, ChatRequest, MAX_FRAME_BYTES, Message, ProviderStatus, Start

router = APIRouter()
chat_schema = ChatRequest.model_json_schema()
chat_schema.pop("$defs")
chat_schema["properties"]["messages"]["items"] = Message.model_json_schema()

# Atomic counter and expiry shared by both transports and all backend workers.
COUNT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], 60) end
return {count, redis.call('TTL', KEYS[1])}
"""


def error(exc: ProviderError, request: ChatRequest | None = None):
    ids = {} if request is None else request.model_dump(include={"request_id", "generation_id"})
    return ChatEvent(type="error", code=exc.code, message=str(exc), retry_after=exc.retry_after, **ids)


async def events(state, request: ChatRequest, token=None, *, location_source="manual", profile_token=None):
    ids = request.model_dump(include={"request_id", "generation_id"})
    try:
        token = token or str(uuid4())
        async with state.sessions.turn(request.session_id, token) as session:
            try:
                async with asyncio.timeout(3):
                    count, ttl = await state.connections.redis.eval(COUNT, 1, f"chat:quota:{request.session_id}")
            except (TimeoutError, RedisError) as exc:
                raise ProviderError("limiter_unavailable", "Text chat is temporarily unavailable.") from exc
            if count > 8:
                raise ProviderError("session_rate_limit", "This chat has reached its request limit.", max(1, ttl))
            yield ChatEvent(type="started", **ids)
            user = request.messages[-1]
            command = parse_command(user.content)
            if command:
                await state.sessions.ensure_owner(request.session_id, token)
                yield ChatEvent(type="profile", profile_command=command.model_dump(), **ids)
                if command.action == "view":
                    # The browser uses a fresh authenticated read for a long-lived voice socket.
                    reply = ("Review your saved choices in the privacy panel." if location_source == "spoken"
                             else describe(await state.profiles.read(profile_token)))
                else:
                    reply = "Review the request in the privacy panel. Choose confirm to make the change."
                yield ChatEvent(type="delta", text=reply, **ids)
            else:
                if session.pending_playback and session.transcript:
                    if request.previous_generation == session.generation_id and request.played_chars:
                        prefix = session.pending_playback[:request.played_chars]
                        if prefix.strip():
                            session.transcript[-1] = Message(role="assistant", content=prefix)
                    session.pending_playback = ""
                decision = await state.llm.classify(session, user.content)
                guidance = session.context.apply(decision, request.result_snapshot_id, location_source)
                if decision.kind in {"cancel", "new_task"}:
                    session.transcript.clear()
                    session.earlier_turns = ""
                    session.compacted_turns = 0
                if "language" in request.model_fields_set:
                    session.language = request.language
                session.generation_id = request.generation_id
                if session.context.location.pending:
                    guidance += " The location label is awaiting user confirmation. Ask the user to review it in Location."
                unresolved = decision.kind == "reference" and session.context.selected_business is None
                recent = [] if unresolved else session.transcript
                turn = request.model_copy(update={"messages": [*recent, user], "language": session.language})
                if unresolved:
                    turn._context = guidance
                else:
                    turn._context = (guidance + " Earlier turn excerpts: " + session.earlier_turns
                                     + " Current structured context: " + json.dumps(session.context.assistant_context(), ensure_ascii=False))
                if request.voice_reply:
                    # Preserve validated user intent even if response generation is interrupted.
                    session.remember(user, "[No confirmed spoken reply.]")
                    await state.sessions.checkpoint(session, token)
                reply = ""
                ctx = session.context
                if decision.kind == "reference" and (unresolved or ctx.business_status or request.result_snapshot_id is not None):
                    match = next((r for r in ctx.results if r.business_id == ctx.selected_business), None)
                    if not match:
                        reply = "I can’t verify that selection. Please review the displayed options."
                    elif decision.reference == "cheapest" and sum(
                            r.price_inr is not None for r in ctx.results[:ctx.visible_count]) < 2:
                        reply = f"Only {match.name} has a published price among these options. There is no price comparison yet."
                        ctx.selected_business = None
                    elif decision.reference == "cheapest":
                        reply = f"{match.name} has a published price of {match.price_inr:g} rupees. This comparison covers displayed options with published prices."
                    else:
                        reply = f"The selected business is {match.name}."
                    yield ChatEvent(type="delta", text=reply, **ids)
                elif decision.retrieval == "more_businesses" and ctx.business_status:
                    previous = ctx.visible_count
                    ctx.visible_count = min(len(ctx.results), previous + 3)
                    if ctx.visible_count > previous:
                        ctx.snapshot_id = uuid4()
                    extra = ctx.results[previous:ctx.visible_count]
                    reply = "Additional matches: " + ", ".join(r.name for r in extra) if extra else "There are no additional verified matches."
                    yield ChatEvent(type="delta", text=reply, **ids)
                elif decision.retrieval in {"business", "more_businesses"} or (
                        decision.retrieval == "none" and ctx.task.business_category and decision.kind in {"modify", "clarification"}):
                    reply = await discover(ctx, state.business_providers, getattr(state, 'web_search', None), state.geocoder)
                    await state.sessions.ensure_owner(request.session_id, token)
                    yield ChatEvent(type="delta", text=reply, **ids)
                elif decision.retrieval != "none":
                    place = session.context.location.current
                    point = place.coordinates if place and place.confirmed and not session.context.location.pending else None
                    reply, sources, code = await retrieve(state.web_search if decision.retrieval == "unsupported_live" else state.weather, decision.retrieval, user.content, point, session.language)
                    if asyncio.current_task().cancelling():
                        raise asyncio.CancelledError
                    await state.sessions.ensure_owner(request.session_id, token)
                    yield ChatEvent(type="sources", sources=sources, code=code, **ids)
                    yield ChatEvent(type="delta", text=reply, **ids)
                else:
                    async with aclosing(state.llm.stream(turn)) as stream:
                        async for chunk in stream:
                            await state.sessions.ensure_owner(request.session_id, token)
                            reply += chunk
                            yield ChatEvent(type="delta", text=chunk, **ids)
                if not reply.strip():
                    raise ProviderError("provider_error", "The provider returned an empty response.")
                if request.voice_reply:
                    session.pending_playback = reply[:2000]
                else:
                    session.remember(user, reply)
        yield ChatEvent(type="done", **ids)
    except RedisError:
        yield error(ProviderError("storage_unavailable", "Temporary session storage is unavailable."), request)
    except ProviderError as exc:
        yield error(exc, request)


@router.post("/api/v1/chat", response_class=StreamingResponse, openapi_extra={
    "requestBody": {"required": True, "content": {"application/json": {"schema": chat_schema}}},
    "responses": {"200": {"content": {"application/x-ndjson": {"schema": {"type": "string"}}}}},
})
async def post_chat(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_FRAME_BYTES:
            return JSONResponse({"code": "input_too_large", "message": "Chat request exceeds 64 KiB."}, 413)
        body.extend(chunk)
    try:
        chat = ChatRequest.model_validate_json(body)
    except ValidationError:
        return JSONResponse({"code": "invalid_request", "message": "Check the chat message format and size."}, 422)

    async def lines():
        async with aclosing(events(request.app.state, chat, profile_token=browser_token(request))) as stream:
            async for event in stream:
                yield event.model_dump_json(exclude_none=True) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store"})


@router.get("/api/v1/providers/status", response_model=ProviderStatus, response_model_exclude_none=True)
async def provider_status(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    state = request.app.state
    result = {"provider": state.settings.ai_provider, "model": state.settings.groq_llm_model,
              "fallback_model": state.settings.groq_fallback_model or None}
    try:
        await state.llm.check()
        return ProviderStatus(status="available", **result)
    except ProviderError as exc:
        return ProviderStatus(status="unavailable", code=exc.code, message=str(exc),
                              retry_after=exc.retry_after, **result)


@router.websocket("/ws/chat")
async def websocket_chat(socket: WebSocket):
    state = socket.app.state
    origin = socket.headers.get("origin")
    if origin and origin not in state.origins:
        await socket.close(code=1008)
        return
    await socket.accept()
    active: Start | None = None
    task: asyncio.Task | None = None

    async def send(event: ChatEvent):
        await socket.send_text(event.model_dump_json(exclude_none=True))

    async def generate(chat: Start):
        try:
            async with aclosing(events(state, chat, profile_token=browser_token(socket))) as stream:
                async for event in stream:
                    await send(event)
        except (WebSocketDisconnect, OSError):
            pass

    async def stop():
        if task is not None and not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    try:
        while True:
            async with asyncio.timeout(120):
                frame = await socket.receive()
            if frame["type"] == "websocket.disconnect":
                return
            raw = frame.get("text")
            if raw is None:
                await socket.close(code=1003)
                return
            if len(raw.encode()) > MAX_FRAME_BYTES:
                await socket.close(code=1009)
                return
            try:
                try:
                    cancel = Cancel.model_validate_json(raw)
                except ValidationError:
                    chat = Start.model_validate_json(raw)
                else:
                    if (task is not None and not task.done() and active is not None
                            and active.request_id == cancel.request_id and active.generation_id == cancel.generation_id):
                        await stop()
                        await send(ChatEvent(type="cancelled", request_id=cancel.request_id,
                                             generation_id=cancel.generation_id))
                    continue
            except ValidationError:
                await send(error(ProviderError("invalid_request", "Check the chat message format and size.")))
                continue

            if task is not None and not task.done():
                await send(error(ProviderError("busy", "Stop the current response before starting another."), chat))
                continue
            active = chat
            task = asyncio.create_task(generate(chat))
    except WebSocketDisconnect:
        pass
    except TimeoutError:
        await socket.close(code=1001)
    finally:
        await stop()
