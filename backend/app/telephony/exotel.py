"""Dedicated inbound-only ASGI service. The browser app is never mounted here."""
import asyncio
import base64
import hashlib
import json
import re
import secrets
from collections import deque
from contextlib import aclosing, suppress
from uuid import uuid4

from fastapi.responses import PlainTextResponse
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect

from app.ai.provider import ProviderError
from app.api.chat import events
from app.config.settings import Settings
from app.core.logging import logger
from app.location.geocoding import lookup
from app.location.models import Location
from app.main import create_app
from app.orchestration.interruption import GenerationOwner
from app.schemas.chat import ChatRequest, Message
from app.search.discovery import discover
from app.telephony.memory import PhoneMemory
from app.telephony.forward import Forward, route_key, permitted
from app.telephony.neural import telephone_voice
from app.telephony.media import Segments, decode, synthesize


def supported_pcm(fmt, rate):
    encoding = str(fmt.get("encoding", "")).strip().casefold()
    width = str(fmt.get("bit_rate", "")).strip().casefold()
    # AgentStream carries mono signed little-endian linear16. Some encoders
    # describe throughput rather than sample width; require an exact rate match.
    codecs = {"raw/slin", "audio/x-raw", "pcm_s16le", "s16le", "linear16", "slin"}
    widths = {"16", "16-bit", "16 bit", "16bit", str(rate * 16),
              f"{rate * 16} bps", f"{rate * 16 // 1000} kbps", f"{rate * 16 // 1000}kbps"}
    return encoding in codecs and width in widths


def stream_start(event, settings):
    start = event["start"]
    fmt = start.get("media_format", {}) if isinstance(start, dict) else {}
    if isinstance(fmt,dict):
        def safe(field, allowed):
            value = str(fmt.get(field, "missing"))
            return value if value in allowed or value == "missing" else "other"
        logger.info("exotel_format encoding=%s rate=%s bits=%s channels=%s",
                    safe("encoding", {"audio/x-raw","raw/slin","audio/l16","slin","pcm","PCM","LINEAR16","linear16","pcm_s16le","audio/pcm","audio/x-l16","audio/x-mulaw","16-bit",""}),
                    safe("sample_rate", {"8000","16000","24000"}), safe("bit_rate", {"16","16-bit","16bit","16 bit","256","128","128000","256000","256kbps","256 kbps",""}),
                    safe("channels", {"1","2"}))
    sid = start["stream_sid"]
    if event["event"] != "start" or event["stream_sid"] != sid or not isinstance(sid,str) or not 1 <= len(sid) <= 128:
        raise ValueError("invalid stream")
    if not isinstance(start["call_sid"],str) or not 1 <= len(start["call_sid"]) <= 128:
        raise ValueError("invalid call")
    if settings.exotel_account_sid and start["account_sid"] != settings.exotel_account_sid:
        raise ValueError("unexpected account")
    fmt = start["media_format"]
    rate = int(fmt["sample_rate"])
    if rate not in (8000,16000,24000) or int(fmt.get("channels",1)) != 1:
        raise ValueError("unsupported audio format")
    # The diagnostic only plays Exotel's documented mono PCM greeting. It never
    # interprets the caller's samples, so input codec labels needn't match.
    if settings.exotel_mode != "diagnostic" and not supported_pcm(fmt, rate):
        raise ValueError("unsupported audio format")
    return sid, rate


class Call:
    def __init__(self, socket, session, stream, rate):
        self.socket, self.state = socket, socket.app.state
        self.session, self.stream, self.rate = session.session_id, stream, rate
        self.owner = GenerationOwner()
        self.fixed_language = False
        self.language = session.language
        self.snapshot = self.receipt = self.pending = None
        self.turns = deque()
        self.choice = None
        self.forward = None

    async def send(self, kind, **body):
        await self.socket.send_json({"event":kind,"stream_sid":self.stream,**body})

    async def say(self, token, text, generation=None):
        pcm = await self.owner.result(token,self.state.synthesize(text,self.language,self.rate))
        for offset in range(0,len(pcm),3200):
            if self.owner.token != token:
                return
            chunk = pcm[offset:offset+3200].ljust(3200,b"\0")
            await self.send("media",media={"payload":base64.b64encode(chunk).decode()})
            if offset == 0:
                logger.info("exotel_first_playback_frame_sent")
            await asyncio.sleep(1600/self.rate)
        label = uuid4().hex
        self.pending = (label,generation,len(text))
        await self.send("mark",mark={"name":label})

    async def stop(self, clear):
        token = self.owner.invalidate()
        self.pending = None
        if token:
            await self.state.sessions.release(self.session,token)
        if clear:
            await self.send("clear")

    async def answer(self, token, audio):
        settings = self.state.settings
        try:
            await self.state.sessions.get(self.session)
            if settings.exotel_mode == "mock":
                await self.say(token,"Simulated reply. This is a test.",None)
                return
            rec = await self.owner.result(token,self.state.stt.transcribe(audio,self.language,True))
            text = rec.text.strip()
            named = {"hindi":"hi-IN","tamil":"ta-IN","english":"en-IN","hinglish":"hinglish"}
            explicit = re.fullmatch(r"(?:speak|switch to|use) (english|tamil|hindi|hinglish)[.!]?",text,re.I)
            if explicit:
                self.memory.pending = self.forward.pending = self.choice = None
                self.language = named[explicit[1].lower()]
                self.fixed_language = True
                await self.say(token,"OK",None)
                return
            if not self.fixed_language:
                self.language = named.get((rec.detected_language or "").lower(),self.language)
            private_reply = await self.memory.command(text)
            if private_reply:
                self.forward.pending = self.choice = None
                await self.say(token,private_reply)
                return
            action = await self.forward.handle(text, (await self.state.sessions.get(self.session)).context,
                                               self.snapshot, self.state.connections.redis)
            if action:
                self.choice = None
                reply, handoff = action
                if handoff:
                    await self.socket.close(code=1000)
                else:
                    await self.say(token,reply)
                return
            gen = uuid4()
            if self.choice and text.lower().strip(" .!?") in ("yes","हाँ","ஆம்"):
                revision, place = self.choice
                def select(loc, label):
                    current = Location(**place.model_dump(),source="spoken",confirmed=True)
                    return loc.model_copy(update={"current":current,"pending":None}), place.display_name[:200]
                await self.state.sessions.update_location(self.session,revision,select)
                self.choice = None
                async with self.state.sessions.turn(self.session,token) as session:
                    response = await discover(session.context,self.state.business_providers, getattr(self.state, 'web_search', None), self.state.geocoder) if session.context.task.business_category else "Location confirmed."
                    self.snapshot = session.context.snapshot_id
                await self.say(token,response)
                return
            self.choice = None
            previous, heard = self.receipt or (None,0)
            req = ChatRequest(session_id=self.session,request_id=uuid4(),generation_id=gen,voice_reply=True,
                previous_generation=previous,played_chars=heard,result_snapshot_id=self.snapshot,
                language=self.language,messages=[Message(role="user",content=text)])
            reply = ""
            async with aclosing(events(self.state,req,token,location_source="spoken")) as stream:
                async for event in stream:
                    if self.owner.token != token:
                        return
                    if event.type=="delta":
                        reply += event.text
                    if event.type=="error":
                        reply = event.message
                    if event.type=="profile":
                        reply = "Persistent preferences are available in the browser. This call uses a guest session."
                        break
            ctx = (await self.state.sessions.get(self.session)).context
            self.snapshot = ctx.snapshot_id
            pending = ctx.location.pending
            if pending:
                found = await self.owner.result(token,lookup(self.state.geocoder,pending.query,"spoken"))
                if found.candidates:
                    place = found.candidates[0]
                    self.choice = (ctx.location.revision,place)
                    reply = "Did you mean " + place.display_name + "? Say yes or give a more specific place."
                else:
                    reply = "I could not verify that place. Please try another locality or landmark."
                gen = None
            spoken = re.sub(r"https?://\S+", "", reply)[:900]
            await self.say(token,spoken,gen if spoken==reply else None)
        except ProviderError:
            await self.say(token,"I could not process that question. Please repeat it.")
        finally:
            audio.clear()


async def run_call(socket):
    state, cfg = socket.app.state, socket.app.state.settings
    async with asyncio.timeout(6):
        socket.state.stage = "connected_frame"
        if (await socket.receive_json())["event"] != "connected":
            raise ValueError("expected connected")
        socket.state.stage = "start_frame"
        start = await socket.receive_json()
        try:
            sid, rate = stream_start(start,cfg)
        except ValueError as exc:
            if str(exc) == "unsupported audio format":
                # After identity validation only. Local, volatile diagnostic
                # for carrier labels unknown to the privacy-filtered event log.
                fmt = start["start"]["media_format"]
                fields = {k: str(fmt[k])[:96] for k in ("encoding","bit_rate","sample_rate","channels") if k in fmt}
                await state.connections.redis.set("exotel:last-unsupported-format",json.dumps(fields),ex=900)
            raise
        seq = int(start["sequence_number"])
        replay = hashlib.sha256(sid.encode()).hexdigest()
        if not await state.connections.redis.set("exotel:seen:"+replay,"1",ex=3600,nx=True):
            raise ValueError("replayed stream")
        socket.state.stage = "session_create"
        session = await state.sessions.create("en-IN")
    socket.state.stage = "call_setup"
    call = Call(socket,session,sid,rate)
    call.memory = PhoneMemory(state,start["start"].get("from",""))
    call.forward = Forward(start["start"]["call_sid"], cfg.exotel_transfer_allowlist)
    vad = Segments(rate,cfg.telephone_buffer_seconds)
    diagnostic = cfg.exotel_mode=="diagnostic"
    greeting = "Hello, this is Vaani, an AI assistant. This is a test." if diagnostic else "Hello, I am Vaani, an AI assistant. How can I help?"
    call.owner.start(lambda token:call.say(token,greeting))
    loop = asyncio.get_running_loop()
    idle = loop.time()+cfg.telephone_idle
    chunks = 0
    packets = deque()
    try:
        socket.state.stage = "active_call"
        logger.info("exotel_session_started")
        while True:
            if call.owner.task and call.owner.task.done():
                call.owner.task.result()
            async with asyncio.timeout_at(idle):
                msg = await socket.receive_json()
            now = loop.time()
            while packets and packets[0]<now-1:
                packets.popleft()
            if len(packets)>=100:
                raise ValueError("frame limit")
            packets.append(now)
            n = int(msg["sequence_number"])
            if msg["stream_sid"] != sid or n <= seq:
                raise ValueError("invalid sequence")
            seq = n
            kind = msg["event"]
            if kind=="stop":
                break
            if kind=="mark":
                if call.pending and msg["mark"]["name"]==call.pending[0]:
                    logger.info("exotel_playback_mark_acknowledged")
                    _,gen,count = call.pending
                    call.receipt = (gen,count) if gen else None
                    call.pending = None
                continue
            if kind=="dtmf":
                if cfg.exotel_mode == "ai" and call.memory.digits is not None:
                    idle = now + cfg.telephone_idle
                    message = await call.memory.digit(msg.get("dtmf",{}).get("digit",""))
                    if message:
                        await call.stop(True)
                        if call.memory.token:
                            profile = await state.profiles.read(call.memory.token)
                            if profile and profile["language"]:
                                call.language = profile["language"]
                                call.fixed_language = True
                        call.owner.start(lambda token:call.say(token,message))
                continue
            if kind!="media":
                raise ValueError("unexpected event")
            media = msg["media"]
            if int(media["chunk"])<=chunks:
                raise ValueError("invalid chunk")
            first_packet = chunks == 0
            chunks = int(media["chunk"])
            pcm = decode(media["payload"])
            if first_packet:
                logger.info("exotel_audio_received")
            if diagnostic or call.memory.digits is not None:
                continue
            for event, segment in vad.push(pcm):
                idle = now+cfg.telephone_idle
                if event=="onset":
                    await call.stop(True)
                else:
                    while call.turns and call.turns[0]<now-60:
                        call.turns.popleft()
                    if len(call.turns)>=cfg.telephone_turns_per_minute or len(call.owner.retired)>=3:
                        raise ValueError("turn limit")
                    call.turns.append(now)
                    call.owner.start(lambda token, data=segment:call.answer(token,data))
    finally:
        try:
            await call.stop(False)
        finally:
            await state.sessions.end(session.session_id)
        logger.info("exotel_session_ended")


def create_ingress(settings=None):
    cfg = settings or Settings()
    shared = create_app(cfg)
    app = FastAPI(lifespan=shared.router.lifespan_context,docs_url=None,redoc_url=None,openapi_url=None)
    app.state.settings = cfg
    app.state.synthesize = telephone_voice(cfg) if cfg.telephony_tts_provider=="azure-f0" and cfg.exotel_mode=="ai" else synthesize
    active = set()
    starts = deque()

    @app.get("/telephony/exotel/destination", include_in_schema=False)
    async def destination(request: Request):
        secret = cfg.exotel_ws_secret.get_secret_value()
        expected = "Basic " + base64.b64encode(("vaani:"+secret).encode()).decode()
        headers = {"Cache-Control":"no-store"}
        if (cfg.telephony_provider != "exotel" or cfg.exotel_mode != "ai" or len(secret)<32 or
                not cfg.exotel_transfer_allowlist or not secrets.compare_digest(
                    expected.encode(), request.headers.get("authorization","").encode())):
            return PlainTextResponse("",status_code=403,headers=headers)
        sid = request.query_params.get("CallSid","")
        if not 1 <= len(sid) <= 128:
            return PlainTextResponse("",status_code=400,headers=headers)
        phone = await app.state.connections.redis.getdel(route_key(sid))
        if isinstance(phone,bytes):
            phone = phone.decode()
        return PlainTextResponse(phone if permitted(phone or "", cfg.exotel_transfer_allowlist) else "", headers=headers)

    @app.websocket("/ws/telephony/exotel")
    async def inbound(socket: WebSocket):
        secret = cfg.exotel_ws_secret.get_secret_value()
        expected = "Basic "+base64.b64encode(("vaani:"+secret).encode()).decode()
        supplied = socket.headers.get("authorization","")
        now = asyncio.get_running_loop().time()
        while starts and starts[0]<now-60:
            starts.popleft()
        if (cfg.telephony_provider!="exotel" or len(secret)<32 or not secrets.compare_digest(
                expected.encode(),supplied.encode()) or len(active)>=cfg.telephone_max_calls or len(starts)>=6
                or (cfg.exotel_mode=="ai" and not cfg.groq_api_key.get_secret_value())):
            await socket.close(code=1008)
            return
        starts.append(now)
        active.add(socket)
        socket.state.stage = "upgrade"
        logger.info("exotel_auth_passed")
        try:
            await socket.accept()
            async with asyncio.timeout(cfg.telephone_duration):
                await run_call(socket)
        except WebSocketDisconnect as exc:
            logger.info("exotel_peer_closed stage=%s code=%d", socket.state.stage, exc.code)
        except (TimeoutError,ValueError,TypeError,KeyError,AttributeError,RuntimeError,OSError) as exc:
            known = {"invalid stream","invalid call","unexpected account","unsupported audio format","expected connected","replayed stream"}
            fields = {"event","start","stream_sid","call_sid","account_sid","sequence_number","media_format","encoding","sample_rate","bit_rate"}
            reason = type(exc).__name__
            if type(exc) is ValueError and str(exc) in known:
                reason = str(exc)
            elif isinstance(exc, KeyError) and exc.args and exc.args[0] in fields:
                reason = "missing_" + exc.args[0]
            logger.warning("exotel_session_rejected_or_expired stage=%s reason=%s requested_close=1008",socket.state.stage,reason)
            with suppress(RuntimeError,OSError):
                await socket.close(code=1008)
        finally:
            active.discard(socket)
            with suppress(RuntimeError,OSError):
                await socket.close()
    return app
