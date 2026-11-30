"""One-shot, destination-bound handoff confirmations."""
import json
import re
import secrets
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field

from app.ai.provider import ProviderError
from app.schemas.chat import Envelope

router = APIRouter(prefix="/api/v1/sessions/{sid}/connections")


class Selection(Envelope):
    snapshot: UUID
    business_id: str = Field(min_length=1, max_length=200)
    method: Literal["dialler", "copy"]


class Confirmation(Envelope):
    ticket: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    confirm: Literal[True]


def resolve(ctx, choice):
    if ctx.snapshot_id != choice.snapshot:
        raise HTTPException(409, "Results changed. Select the business again.")
    row = next((r for r in ctx.results[:ctx.visible_count] if r.business_id == choice.business_id), None)
    if not row or not row.field_sources.get("phone") or "phone" in row.conflicts or not re.fullmatch(
            r"\+[1-9][0-9]{6,14}", row.phone or ""):
        raise HTTPException(422, "A sourced international number is required.")
    return {"name":row.name, "phone":row.phone, "method":choice.method, "sources":row.field_sources["phone"]}


async def context(request, sid):
    try:
        return (await request.app.state.sessions.get(sid)).context
    except ProviderError as exc:
        raise HTTPException(404, "Session ended.") from exc


@router.post("")
async def prepare(sid: UUID, choice: Selection, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    destination = resolve(await context(request, sid), choice)
    ticket = secrets.token_urlsafe(32)
    await request.app.state.connections.redis.set(f"connection:{sid}",json.dumps(
        [ticket, choice.model_dump(mode="json"), destination]),ex=60)
    return {**destination,"ticket":ticket}


@router.post("/confirm")
async def confirm(sid: UUID, body: Confirmation, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    script = """local v=redis.call('GET',KEYS[1])
    if v and cjson.decode(v)[1]==ARGV[1] then redis.call('DEL',KEYS[1]); return v end"""
    raw = await request.app.state.connections.redis.eval(script,1,f"connection:{sid}",body.ticket)
    if not raw:
        raise HTTPException(409,"Confirmation expired. Select again.")
    _, choice, reviewed = json.loads(raw)
    if resolve(await context(request,sid), Selection(**choice)) != reviewed:
        raise HTTPException(409,"Listing changed. Select again.")
    return reviewed
