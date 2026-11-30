"""Private, two-role signalling for the single-worker Compose demonstration."""
import asyncio
import secrets
from dataclasses import dataclass, field

from fastapi import APIRouter, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from typing import Literal
from app.schemas.chat import Envelope

router = APIRouter()
INVITE_SECONDS = 60
CALL_SECONDS = 900


class Invite(Envelope):
    confirm: Literal[True]


@dataclass
class Room:
    keys: dict
    peers: dict = field(default_factory=dict)
    phase: str = "waiting"
    timer: asyncio.TimerHandle | None = None


async def finish(rooms, rid, reason):
    room = rooms.pop(rid,None)
    if room:
        room.timer.cancel()
        for socket in list(room.peers.values()):
            try:
                await socket.send_json({"type":reason})
                await socket.close()
            except (RuntimeError, OSError, WebSocketDisconnect):
                pass


def deadline(rooms, rid, seconds, reason):
    room = rooms[rid]
    if room.timer:
        room.timer.cancel()
    room.timer = asyncio.get_running_loop().call_later(seconds, lambda: asyncio.create_task(finish(rooms,rid,reason)))


@router.post("/api/v1/transfers")
async def invite(body: Invite, request: Request, response: Response):
    rooms = request.app.state.transfers
    if len(rooms) >= 32:
        raise HTTPException(503, "Test receivers are busy.")
    rid = secrets.token_urlsafe(20)
    keys = {role:secrets.token_urlsafe(32) for role in ("caller","receiver")}
    rooms[rid] = Room(keys)
    deadline(rooms,rid,INVITE_SECONDS,"timeout")
    response.headers["Cache-Control"] = "no-store"
    return {"room":rid, **keys}


@router.websocket("/ws/transfer")
async def signal(socket: WebSocket):
    if socket.headers.get("origin") not in socket.app.state.origins:
        await socket.close(code=1008)
        return
    await socket.accept()
    rooms = socket.app.state.transfers
    joined = False
    try:
        async with asyncio.timeout(5):
            join = await socket.receive_json()
        rid, role, key = join["room"], join["role"], join["key"]
        room = rooms.get(rid)
        if not room or role not in room.keys or not secrets.compare_digest(key,room.keys[role]):
            await socket.close(code=1008)
            return
        if role in room.peers:
            await socket.send_json({"type":"busy"})
            await socket.close()
            return
        room.peers[role] = socket
        joined = True
        other = "receiver" if role == "caller" else "caller"
        await socket.send_json({"type":"waiting"})
        if other in room.peers:
            await room.peers["receiver"].send_json({"type":"incoming"})
        frames = 0
        while rid in rooms:
            msg = await socket.receive_json()
            kind = msg["type"]
            frames += 1
            if frames > 256:
                break
            if kind in ("disconnect","failed"):
                await finish(rooms,rid,"disconnected" if kind=="disconnect" else "failed")
                return
            peer = room.peers.get(other)
            if not peer:
                break
            if role=="receiver" and kind=="reject" and room.phase=="waiting":
                await finish(rooms,rid,"rejected")
                return
            if role=="receiver" and kind=="accept" and room.phase=="waiting":
                room.phase = "accepted"
                deadline(rooms,rid,30,"timeout")
                await peer.send_json({"type":"accepted"})
            elif (role,kind,room.phase) in (("caller","offer","accepted"),("receiver","answer","offer")):
                sdp = msg["sdp"]
                if not isinstance(sdp,str) or len(sdp)>48000:
                    break
                room.phase = kind
                await peer.send_json({"type":kind,"sdp":sdp})
                if kind=="answer":
                    deadline(rooms,rid,CALL_SECONDS,"timeout")
            elif kind=="ice" and room.phase in ("accepted","offer","answer"):
                candidate = msg["candidate"]
                if not isinstance(candidate,dict) or len(str(candidate))>4096:
                    break
                await peer.send_json({"type":"ice","candidate":{k:candidate[k] for k in
                    ("candidate","sdpMid","sdpMLineIndex","usernameFragment") if k in candidate}})
            else:
                break
    except (WebSocketDisconnect, OSError, RuntimeError, ValueError, KeyError, TypeError, TimeoutError):
        pass
    finally:
        if joined:
            await finish(rooms,rid,"disconnected")
        else:
            try:
                await socket.close()
            except RuntimeError:
                pass
