from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from redis.exceptions import RedisError

from app.ai.provider import ProviderError
from app.conversation.context import Session
from app.schemas.chat import Envelope, Language

router = APIRouter(prefix="/api/v1/sessions")


class CreateSession(Envelope):
    language: Language = "en-IN"


@router.post("", status_code=201, response_model=Session)
async def create(request: Request, response: Response, body: CreateSession = CreateSession()):
    response.headers["Cache-Control"] = "no-store"
    try:
        return await request.app.state.sessions.create(body.language)
    except RedisError:
        raise HTTPException(503, "Temporary session storage is unavailable.") from None


@router.get("/{session_id}", response_model=Session)
async def retrieve(session_id: UUID, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        return await request.app.state.sessions.get(session_id)
    except ProviderError as exc:
        raise HTTPException(404, str(exc)) from None
    except RedisError:
        raise HTTPException(503, "Temporary session storage is unavailable.") from None


@router.get("/{session_id}/businesses")
async def businesses(session_id: UUID, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        ctx = (await request.app.state.sessions.get(session_id)).context
        return {"snapshot": ctx.snapshot_id, "status": ctx.business_status,
                "results": ctx.results[:ctx.visible_count], "total": len(ctx.results)}
    except ProviderError as exc:
        raise HTTPException(404, str(exc)) from None
    except RedisError:
        raise HTTPException(503, "Temporary session storage is unavailable.") from None


@router.delete("/{session_id}", status_code=204)
async def end(session_id: UUID, request: Request):
    try:
        await request.app.state.sessions.end(session_id)
    except RedisError:
        raise HTTPException(503, "Temporary session storage is unavailable.") from None
