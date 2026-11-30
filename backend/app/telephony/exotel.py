"""Dedicated inbound-only ASGI service. The browser app is never mounted here."""
import asyncio
import traceback
import wave
import base64
import hashlib
import json
import re
import secrets
from collections import deque
from contextlib import aclosing, asynccontextmanager, suppress
from time import monotonic
from uuid import uuid4

from fastapi.responses import PlainTextResponse
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from app.ai.provider import ProviderError
from app.api.chat import emergency_reply, events
from app.config.settings import Settings
from app.core.logging import logger
from app.location.geocoding import indian_pin, lookup, qualified_spelling, spelling_suggestion
from app.location.models import Location, SpokenPlace
from app.main import create_app
from app.orchestration.interruption import GenerationOwner
from app.schemas.chat import ChatRequest, Message
from app.search.discovery import discover
from app.telephony.progress import PROGRESS_OPERATIONS, progress_text, gratitude, generic_closing
from app.telephony.memory import PhoneMemory
from app.telephony.forward import Forward, route_key, permitted
from app.telephony.neural import telephone_voice
from app.telephony.media import PlaybackReference, Segments, TrafficBudget, decode, synthesize


PROGRESS_REMINDER = 6.5


def supported_pcm(fmt, rate):
    encoding = str(fmt.get("encoding", "")).strip().casefold()
    width = str(fmt.get("bit_rate", "")).strip().casefold()
    # AgentStream carries mono signed little-endian linear16. Some encoders
    # describe throughput rather than sample width; require an exact rate match.
    # Observed authenticated Voicebot descriptor. "base64" names the transfer
    # encoding; Exotel documents the payload as mono signed little-endian PCM16.
    # The carrier's 128kbps label does not describe the PCM sample width.
    if encoding == "base64":
        return rate == 16000 and width == "128kbps"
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
                    safe("encoding", {"base64","audio/x-raw","raw/slin","audio/l16","slin","pcm","PCM","LINEAR16","linear16","pcm_s16le","audio/pcm","audio/x-l16","audio/x-mulaw","16-bit",""}),
                    safe("sample_rate", {"8000","16000","24000"}), safe("bit_rate", {"128kbps","16","16-bit","16bit","16 bit","256","128","128000","256000","256kbps","256 kbps",""}),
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
        self.recognizing = None
        self.continuation = bytearray()
        self.turns = deque()
        self.announced = set()
        self.saved_offer = None
        self.choice = None
        self.awaiting_location = False
        self.unresolved_place = None
        self.forward = None
        self.last_output = monotonic()
        self.progress_playback = False
        self.playing = False
        self.playback = PlaybackReference(rate)
        self.mark_sent = None

    @asynccontextmanager
    async def stage(self, name, token):
        started = monotonic()
        notice = None
        async def announce():
            started_at = monotonic()
            if name not in PROGRESS_OPERATIONS:
                await asyncio.sleep(PROGRESS_REMINDER)
                if self.owner.token == token and "understanding" not in self.announced:
                    self.announced.add("understanding")
                    await self.say(token, progress_text("understanding", self.language), progress=True)
                return
            await asyncio.sleep(0.15)
            if self.owner.token == token and name not in self.announced:
                self.announced.add(name)
                await self.say(token, progress_text(name, self.language), progress=True)
            await asyncio.sleep(max(0, started_at + PROGRESS_REMINDER - monotonic()))
            if self.owner.token == token and "delayed" not in self.announced:
                self.announced.add("delayed")
                await self.say(token, progress_text("delayed", self.language), progress=True)

        if name in PROGRESS_OPERATIONS or name in {"whisper", "routing", "generation", "location_extraction"}:
            notice = asyncio.create_task(announce())
        outcome = "ok"
        try:
            yield
        except asyncio.CancelledError:
            outcome = "cancelled"
            raise
        except Exception:
            outcome = "failed"
            raise
        finally:
            if notice:
                notice.cancel()
                await asyncio.gather(notice, return_exceptions=True)
            logger.info("exotel_stage name=%s outcome=%s elapsed_ms=%d", name, outcome,
                        (monotonic() - started) * 1000)

    async def send(self, kind, **body):
        await self.socket.send_json({"event":kind,"stream_sid":self.stream,**body})

    async def say(self, token, text, generation=None, *, progress=False):
        logger.info("exotel_synthesis_started")
        try:
            async with self.stage("synthesis",token):
                pcm = await self.owner.result(token,self.state.synthesize(text,self.language,self.rate))
        except (TimeoutError, OSError, ValueError, wave.Error, ProviderError):
            logger.warning("exotel_playback_unavailable")
            return
        if self.progress_playback:
            await self.send("clear")
            self.pending = None
        self.pending = None
        self.progress_playback = progress
        self.playing = True
        for offset in range(0,len(pcm),3200):
            if self.owner.token != token:
                return
            chunk = pcm[offset:offset+3200].ljust(3200,b"\0")
            self.playback.remember(chunk)
            await self.send("media",media={"payload":base64.b64encode(chunk).decode()})
            if offset == 0:
                logger.info("exotel_first_playback_frame_sent")
            await asyncio.sleep(1600/self.rate)
        label = ("progress-" if progress else "") + uuid4().hex
        self.pending = (label,generation,len(text))
        self.mark_sent = self.last_output = monotonic()
        await self.send("mark",mark={"name":label})

    async def stop(self, clear):
        token = self.owner.invalidate()
        self.announced.clear()
        self.pending = None
        self.progress_playback = False
        self.playing = False
        if token:
            await self.state.sessions.release(self.session,token)
        if clear:
            await self.send("clear")

    def location_retry(self):
        if self.language in ("hi-IN", "hinglish"):
            return "कृपया सिर्फ़ इलाका या लैंडमार्क दोबारा बताएं। चाहें तो शहर, ज़िला या छह अंकों का पिन कोड बताएं।"
        return "Please repeat just the locality or landmark. You can add the city or district, or give a six-digit PIN code."

    async def locate(self, token, proposal, revision):
        self.choice = None
        if proposal.kind != "place" or not proposal.query:
            return self.location_retry()
        self.unresolved_place = proposal.query
        async with self.stage("geocoding", token):
            found = await self.owner.result(token, lookup(
                self.state.geocoder, proposal.query, "spoken", alternate=proposal.alternate, india=True))
        logger.info("exotel_location_lookup status=%s candidates=%d", found.status, len(found.candidates))
        if found.status in {"rate_limited", "unavailable"}:
            return ("अभी नक्शे से जगह की पुष्टि नहीं हो सकी। आपकी खोज याद है। थोड़ी देर में फिर बताएं।"
                    if self.language in ("hi-IN", "hinglish") else
                    "The map service is unavailable right now. I still have your request. Please give me the area again in a moment.")
        if not found.candidates:
            return self.location_retry()
        place = found.candidates[0]
        # Retain enough of the provider address to distinguish same-name places.
        parts = [part.strip() for part in place.display_name.split(",") if part.strip()]
        label = ", ".join(dict.fromkeys(parts[:4]))
        for other in found.candidates[1:]:
            if other.coordinates == place.coordinates:
                continue
            other_parts = [part.strip() for part in other.display_name.split(",") if part.strip()]
            if parts[:4] == other_parts[:4]:
                if parts == other_parts:
                    return self.location_retry()
                label = ", ".join(dict.fromkeys(parts))
        self.choice = (revision, place)
        if self.language in ("hi-IN", "hinglish"):
            return f"क्या आप {label} के पास खोज चाहते हैं? हाँ कहें या इलाका सुधारें।"
        return f"Did you mean {label}? Say yes, or correct the location."

    async def extract_place(self, token, text):
        if pin := indian_pin(text):
            return SpokenPlace(kind="place", query=pin)
        # A short, qualified map name can sound like unrelated English words.
        # Check geographic evidence before allowing the model to change the subject.
        indexed = await self.owner.result(token, asyncio.to_thread(qualified_spelling, text))
        if indexed:
            return SpokenPlace(kind="place", query=text, alternate=indexed)
        try:
            async with self.stage("location_extraction", token):
                proposal = await self.owner.result(token, self.state.llm.spoken_place(text, self.unresolved_place))
        except ProviderError:
            proposal = SpokenPlace(kind="unclear")
        if proposal.kind == "unclear" and 1 <= len(text) <= 160:
            indexed = await self.owner.result(token, asyncio.to_thread(spelling_suggestion, text))
            if indexed:
                proposal = SpokenPlace(kind="place", query=text, alternate=indexed)
        logger.info("exotel_location_extraction result=%s alternate=%d", proposal.kind, bool(proposal.alternate))
        return proposal

    async def answer(self, token, audio):
        settings = self.state.settings
        try:
            session = await self.state.sessions.get(self.session)
            if settings.exotel_mode == "mock":
                await self.say(token,"Simulated reply. This is a test.",None)
                return
            logger.info("exotel_transcription_started")
            stt_options = {}
            if self.awaiting_location:
                stt_options["prompt"] = (
                    "भारत का इलाका, शहर, ज़िला, लैंडमार्क या छह अंकों का पिन कोड।"
                    if self.language in ("hi-IN", "hinglish") else
                    "Indian locality, city, district, landmark or six-digit postal PIN.")
            self.recognizing = audio
            try:
                async with self.stage("whisper",token):
                    rec = await self.owner.result(token,self.state.stt.transcribe(audio,self.language,not (self.fixed_language or self.awaiting_location), **stt_options))
            finally:
                if self.recognizing is audio:
                    self.recognizing = None
            logger.info("exotel_transcription_completed")
            text = rec.text.strip()
            named = {"hindi":"hi-IN","tamil":"ta-IN","english":"en-IN","hinglish":"hinglish"}
            aliases = {"हिंदी":"hindi","हिन्दी":"hindi","अंग्रेजी":"english","अंग्रेज़ी":"english","हिंग्लिश":"hinglish","इंग्लिश":"english","तमिल":"tamil"}
            explicit = re.fullmatch(r"(?:please |कृपया )?(?:(?:speak|switch to|use|talk in) )?(english|tamil|hindi|hinglish|हिंदी|हिन्दी|अंग्रेजी|अंग्रेज़ी|हिंग्लिश|इंग्लिश|तमिल)(?: (?:में|mein|me)(?: (?:बोलो|बोलिए|बात करो|bolo|baat karo))?)?[.!।]?",text,re.I)
            if explicit:
                self.memory.pending = self.forward.pending = None
                self.language = named[aliases.get(explicit[1].lower(),explicit[1].lower())]
                self.fixed_language = True
                logger.info("exotel_language choice=%s fixed=1", self.language)
                await self.say(token,"ठीक है।" if self.language in ("hi-IN","hinglish") else "OK",None)
                return
            if not self.fixed_language and not self.awaiting_location:
                detected = (rec.detected_language or "").lower()
                codes = {"hi":"hi-IN","en":"en-IN","ta":"ta-IN",**named}
                self.language = codes.get(detected,self.language)
                if re.search(r"[ऀ-ॿ]", text):
                    self.language = "hi-IN"
            hindi = self.language in ("hi-IN","hinglish")
            logger.info("exotel_language choice=%s fixed=%d", self.language, self.fixed_language)
            urgent = emergency_reply(text,self.language)
            if urgent:
                self.choice = self.saved_offer = self.forward.pending = self.memory.pending = None
                self.awaiting_location = False
                self.unresolved_place = None
                await self.say(token,urgent)
                return
            answer = text.casefold().strip(" .!?।")
            yes = bool(re.fullmatch(r"(?:yes|yeah|yep)(?:[, ]+(?:please|correct|that.s (?:right|correct)|go ahead|it is))?|that.s (?:right|correct)|correct|(?:जी )?(?:हाँ|हां)(?:[, ]+(?:जी|सही है|बिल्कुल))?|(?:ji )?haan?|ஆம்", answer))
            saved, self.saved_offer = self.saved_offer, None
            if saved and yes and self.memory.token:
                text = saved
            private_reply = await self.memory.command(text)
            if private_reply:
                self.forward.pending = self.choice = None
                await self.say(token,private_reply)
                return
            action = await self.forward.handle(text, session.context,
                                               self.snapshot, self.state.connections.redis)
            if action:
                self.choice = None
                reply, handoff = action
                if handoff:
                    await self.say(token, progress_text("transfer", self.language))
                    await self.socket.close(code=1000)
                else:
                    await self.say(token,reply)
                return
            gen = uuid4()
            if self.choice and yes:
                revision, place = self.choice
                def select(loc, label):
                    current = Location(**place.model_dump(),source="spoken",confirmed=True)
                    return loc.model_copy(update={"current":current,"pending":None}), place.display_name[:200]
                await self.state.sessions.update_location(self.session,revision,select)
                self.choice = None
                self.awaiting_location = False
                self.unresolved_place = None
                logger.info("exotel_location_confirmed")
                async with self.state.sessions.turn(self.session,token) as session:
                    response = "Location confirmed."
                    if session.context.task.business_category:
                        response = await discover(session.context,self.state.business_providers, getattr(self.state, 'web_search', None), self.state.geocoder, self.language, stage=lambda name: self.stage(name, token))
                    self.snapshot = session.context.snapshot_id
                await self.say(token,response)
                return
            if gratitude(text):
                await self.say(token, progress_text("thanks", self.language))
                return
            if self.awaiting_location:
                proposal = await self.extract_place(token, text)
                if proposal.kind != "other":
                    await self.say(token, await self.locate(token, proposal, session.context.location.revision))
                    return
                self.awaiting_location = False
                self.unresolved_place = None
            self.choice = None
            previous, heard = self.receipt or (None,0)
            req = ChatRequest(session_id=self.session,request_id=uuid4(),generation_id=gen,voice_reply=True,
                previous_generation=previous,played_chars=heard,result_snapshot_id=self.snapshot,
                language=self.language,messages=[Message(role="user",content=text)])
            reply = ""
            logger.info("exotel_conversation_started")
            async with aclosing(events(self.state,req,token,location_source="spoken",
                                       stage=lambda name: self.stage(name, token))) as stream:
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
            logger.info("exotel_conversation_completed")
            ctx = (await self.state.sessions.get(self.session)).context
            self.snapshot = ctx.snapshot_id
            pending = ctx.location.pending
            self.awaiting_location = bool(pending or (ctx.task.business_category and not ctx.location.current))
            if (ctx.task.business_category and not ctx.location.current and not pending and self.memory.token):
                profile = await self.state.profiles.read(self.memory.token)
                if profile and profile["locality"]:
                    self.saved_offer = profile["locality"]
                    reply = (f"क्या आपके सहेजे गए इलाके {self.saved_offer} के पास खोजूँ?" if hindi else
                             f"Should I search near your saved locality, {self.saved_offer}, or somewhere else?")
                    gen = None
            if pending:
                proposal = await self.extract_place(token, pending.query)
                proposal = SpokenPlace(kind="place", query=proposal.query or pending.query, alternate=proposal.alternate)
                reply = await self.locate(token, proposal, ctx.location.revision)
                gen = None
            spoken = re.sub(r"https?://\S+", "", reply)[:900]
            if generic_closing(spoken):
                spoken = progress_text("repeat", self.language)
            await self.say(token,spoken,gen if spoken==reply else None)
        except (ProviderError, TimeoutError, RedisError, SQLAlchemyError) as exc:
            logger.warning("exotel_turn_unavailable type=%s", type(exc).__name__)
            reply = self.location_retry() if self.awaiting_location else (
                "कृपया सवाल फिर से कहें।" if self.language in ("hi-IN","hinglish") else "I could not process that question. Please repeat it.")
            await self.say(token, reply)
        finally:
            audio.clear()


async def run_call(socket):
    state, cfg = socket.app.state, socket.app.state.settings
    accepted_at = monotonic()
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
    last_chunk = -1
    media_count = 0
    first_stamp = None
    measured_bytes = 0
    traffic = TrafficBudget(rate, loop.time())
    total_bytes = skipped_keypad = skipped_mode = unsequenced_media = 0
    next_report = loop.time()+5
    throttle_notice = 0
    def report():
        logger.info("exotel_media_summary mode=%s packets=%d bytes=%d frames=%d quiet=%d rms_max=%d peak=%d noise=%d onsets=%d echo=%d keypad_skip=%d diagnostic_skip=%d unsequenced_media=%d playing=%d",
                    cfg.exotel_mode, media_count, total_bytes, vad.frames, vad.silent, vad.max_rms, vad.peak,
                    vad.floor, vad.onsets, vad.echo, skipped_keypad, skipped_mode, unsequenced_media, call.playing)
        vad.max_rms = vad.peak = 0
    reported_unsequenced = False
    try:
        socket.state.stage = "active_call"
        logger.info("exotel_session_started setup_ms=%d", (monotonic()-accepted_at)*1000)
        while True:
            socket.state.stage = "playback_or_turn_task"
            if call.owner.task and call.owner.task.done():
                call.owner.task.result()
            socket.state.stage = "receive_event"
            # Provider work and outgoing playback are not caller silence. The
            # outer absolute call deadline remains in force during every turn.
            deadline = max(idle, call.last_output + cfg.telephone_idle)
            try:
                async with asyncio.timeout_at(deadline):
                    msg = await socket.receive_json()
            except TimeoutError:
                if call.owner.task and not call.owner.task.done():
                    idle = loop.time() + cfg.telephone_idle
                    continue
                if call.last_output + cfg.telephone_idle > loop.time():
                    continue
                socket.state.stage = "caller_idle"
                raise
            now = loop.time()
            traffic.charge(now)
            if now >= next_report:
                report()
                next_report = now+5
            socket.state.stage = "event_sequence"
            kind = msg.get("event")
            if "sequence_number" not in msg:
                unsequenced_media += kind == "media"
                if not reported_unsequenced:
                    label = kind if kind in ("mark","media","stop","clear","dtmf") else "other"
                    logger.info("exotel_unsequenced_event kind=%s",label)
                    reported_unsequenced = True
                # An acknowledgement is bound to this stream and its outstanding
                # playback token. Other unsequenced frames cannot advance state.
                if (kind != "mark" or msg.get("stream_sid") != sid or not call.pending
                        or not isinstance(msg.get("mark"),dict) or msg["mark"].get("name") != call.pending[0]):
                    continue
            else:
                n = int(msg["sequence_number"])
                if msg["stream_sid"] != sid:
                    raise ValueError("stream mismatch")
                if n <= seq:
                    logger.info("exotel_stale_frame_discarded")
                    continue
                seq = n
            if kind=="stop":
                logger.info("exotel_carrier_stop elapsed_ms=%d",(monotonic()-accepted_at)*1000)
                break
            if kind=="mark":
                if call.pending and msg["mark"]["name"]==call.pending[0]:
                    logger.info("exotel_playback_mark_acknowledged elapsed_ms=%d",(monotonic()-call.mark_sent)*1000)
                    call.playing = False
                    call.progress_playback = False
                    _,gen,count = call.pending
                    if gen:
                        call.receipt = (gen,count)
                    call.pending = None
                continue
            if kind=="dtmf":
                if cfg.exotel_mode == "ai" and call.memory.digits is not None:
                    idle = now + cfg.telephone_idle
                    try:
                        message = await call.memory.digit(msg.get("dtmf",{}).get("digit",""))
                    except (RedisError, SQLAlchemyError, TimeoutError):
                        call.memory.token = call.memory.digits = None
                        message = "Profile access is unavailable. Continuing as a guest."
                    if message:
                        await call.stop(True)
                        if call.memory.token:
                            try:
                                profile = await state.profiles.read(call.memory.token)
                            except (SQLAlchemyError, TimeoutError):
                                call.memory.token = None
                                profile = None
                                message = "Profile access is unavailable. Continuing as a guest."
                            if profile and profile["language"]:
                                call.language = profile["language"]
                                call.fixed_language = True
                        call.owner.start(lambda token:call.say(token,message))
                continue
            if kind!="media":
                raise ValueError("unexpected event")
            socket.state.stage = "media_header"
            media = msg["media"]
            chunk_number = int(media["chunk"])
            if chunk_number <= last_chunk:
                raise ValueError("invalid chunk")
            last_chunk = chunk_number
            socket.state.stage = "decode_media"
            pcm = decode(media["payload"])
            traffic.charge(now,len(pcm))
            total_bytes += len(pcm)
            media_count += 1
            if media_count == 1:
                logger.info("exotel_audio_received bytes=%d elapsed_ms=%d",len(pcm),(monotonic()-accepted_at)*1000)
            # Compare payload throughput with the carrier clock; keep audio transient.
            if media_count <= 10:
                stamp = str(media.get("timestamp",""))
                if stamp.isascii() and stamp.isdigit() and len(stamp)<=13:
                    ms = int(stamp)
                    if media_count == 1:
                        first_stamp = ms
                    elif media_count == 10 and first_stamp is not None and ms > first_stamp:
                        logger.info("exotel_media_window bytes=%d elapsed_ms=%d",measured_bytes,ms-first_stamp)
                measured_bytes += len(pcm)
            if diagnostic or call.memory.digits is not None:
                skipped_mode += diagnostic
                skipped_keypad += call.memory.digits is not None
                continue
            socket.state.stage = "voice_activity"
            for event, segment in vad.push(pcm, silence_frames=40 if call.language in ("hi-IN","hinglish") else 30,
                                           playback=call.playback if call.playing else None):
                idle = now+cfg.telephone_idle
                if event=="onset":
                    logger.info("exotel_vad_onset playback=%d elapsed_ms=%d",call.playing,(monotonic()-accepted_at)*1000)
                    if call.recognizing is not None:
                        call.continuation[:] = call.recognizing
                    await call.stop(True)
                else:
                    logger.info("exotel_vad_segment audio_ms=%d",len(segment)//32)
                    while call.turns and call.turns[0]<now-60:
                        call.turns.popleft()
                    if len(call.turns)>=cfg.telephone_turns_per_minute or len(call.owner.retired)>=3:
                        segment.clear()
                        call.continuation.clear()
                        logger.info("exotel_turn_throttled")
                        if now >= throttle_notice and len(call.owner.retired)<3:
                            throttle_notice = now+10
                            message = ("कृपया थोड़ी देर बाद फिर पूछें।" if call.language in ("hi-IN","hinglish")
                                       else "Please wait a moment before your next question.")
                            call.owner.start(lambda token:call.say(token,message))
                        continue
                    if call.continuation:
                        if len(call.continuation) + len(segment) <= vad.limit:
                            segment[:0] = call.continuation
                        call.continuation.clear()
                    call.turns.append(now)
                    call.owner.start(lambda token, data=segment:call.answer(token,data))
    finally:
        report()
        call.continuation.clear()
        try:
            await call.stop(False)
        finally:
            await state.sessions.end(session.session_id)
        logger.info("exotel_session_ended elapsed_ms=%d",(monotonic()-accepted_at)*1000)


def create_ingress(settings=None):
    cfg = settings or Settings()
    if cfg.exotel_mode == "ai":
        if cfg.telephony_provider != "exotel" or len(cfg.exotel_ws_secret.get_secret_value()) < 32:
            raise ValueError("AI telephone mode requires Exotel and a configured WebSocket secret")
        if not cfg.groq_api_key.get_secret_value().strip() or cfg.ai_provider != "groq":
            raise ValueError("AI telephone mode requires configured Groq credentials")
    logger.info("exotel_configuration mode=%s tts=%s profile_available=%d forwarding_configured=%d idle_s=%d duration_s=%d",
                cfg.exotel_mode,cfg.telephony_tts_provider,len(cfg.phone_profile_secret.get_secret_value())>=32,
                bool(cfg.exotel_transfer_allowlist),cfg.telephone_idle,cfg.telephone_duration)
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
        reason = None
        if cfg.telephony_provider!="exotel" or len(secret)<32 or (cfg.exotel_mode=="ai" and not cfg.groq_api_key.get_secret_value()):
            reason = "configuration"
        elif not secrets.compare_digest(expected.encode(),supplied.encode()):
            reason = "authentication"
        elif len(active)>=cfg.telephone_max_calls or len(starts)>=6:
            reason = "capacity"
        if reason:
            logger.info("exotel_upgrade_refused reason=%s", reason)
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
            known = {"invalid stream","invalid call","unexpected account","unsupported audio format","expected connected","replayed stream","frame limit","turn limit","stream mismatch","invalid sequence","invalid chunk","unexpected event","oversized media","invalid PCM","invalid base64"}
            fields = {"event","start","stream_sid","call_sid","account_sid","sequence_number","media_format","encoding","sample_rate","bit_rate"}
            reason = type(exc).__name__
            if type(exc) is ValueError and str(exc) in known:
                reason = str(exc)
            elif isinstance(exc, KeyError) and exc.args and exc.args[0] in fields:
                reason = "missing_" + exc.args[0]
            site = traceback.extract_tb(exc.__traceback__)[-1]
            logger.warning("exotel_session_rejected_or_expired stage=%s reason=%s function=%s line=%d requested_close=1008",
                           socket.state.stage,reason,site.name,site.lineno)
            with suppress(RuntimeError,OSError):
                await socket.close(code=1008)
        finally:
            active.discard(socket)
            with suppress(RuntimeError,OSError):
                await socket.close()
    return app
