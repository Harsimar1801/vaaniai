"""Opt-in provider-backed test. Run via stdin inside the telephone container.

Default destination is loopback. An optional argument selects the operator's
existing Quick Tunnel hostname. Only synthetic audio is used; no PSTN leg.
"""
import asyncio
import audioop
import base64
import json
import os
import re
import sys
from uuid import uuid4

import httpx
from websockets.asyncio.client import connect

from app.ai.provider import ProviderError
from app.config.settings import Settings
from app.speech.transcription import GroqWhisper
from app.telephony.neural import telephone_voice


async def scenario(url, auth, scenario_name, prompts, recognize):
    sid = uuid4().hex
    sequence = 1
    elapsed_ms = 0
    async with asyncio.timeout(115), connect(url, additional_headers={"Authorization":auth}) as ws:
        async def send(event, **fields):
            nonlocal sequence
            await ws.send(json.dumps(dict(event=event, stream_sid=sid, sequence_number=sequence, **fields)))
            sequence += 1

        async def audio(pcm):
            nonlocal elapsed_ms
            offset = 0
            while offset < len(pcm):
                size = (640, 1600, 3200)[sequence % 3]
                packet = pcm[offset:offset+size]
                offset += len(packet)
                await send("media", media={"chunk":sequence, "timestamp":elapsed_ms,
                                           "payload":base64.b64encode(packet).decode()})
                elapsed_ms += len(packet) // 32
                await asyncio.sleep(len(packet)/32000)

        async def playback(expect_clear=False):
            output = bytearray()
            while True:
                msg = json.loads(await ws.recv())
                assert msg["stream_sid"] == sid
                if msg["event"] == "clear":
                    expect_clear = False
                    output.clear()
                elif msg["event"] == "media" and not expect_clear:
                    output.extend(base64.b64decode(msg["media"]["payload"], validate=True))
                elif msg["event"] == "mark" and not expect_clear:
                    await send("mark", mark=msg["mark"])
                    if msg["mark"]["name"].startswith("progress-"):
                        output.clear()
                        continue
                    assert any(output)
                    return output

        async def verify_audio(output, language):
            # A temporary connection failure in the verifier says nothing
            # about the already delivered audio. Retry verification once.
            try:
                return await recognize.transcribe(output, language, False)
            except ProviderError as exc:
                if exc.code != "timeout":
                    raise
                return await recognize.transcribe(output, language, False)

        await ws.send(json.dumps({"event":"connected"}))
        await send("start", start={"stream_sid":sid, "call_sid":"synthetic",
                   "account_sid":os.getenv("EXOTEL_ACCOUNT_SID",""),
                   "media_format":{"encoding":"base64","bit_rate":"128kbps","sample_rate":16000}})
        if scenario_name == "interrupt":
            assert json.loads(await ws.recv())["event"] == "media"
        else:
            await audio(bytes(32000))
            await playback()
        for number, (pcm, language, expected) in enumerate(prompts, 1):
            await audio(pcm + bytes(32000))
            if scenario_name == "change" and number == 3:
                # Interrupt a live search only after its progress audio reaches the socket.
                while True:
                    frame = json.loads(await ws.recv())
                    if frame["event"] == "mark":
                        assert frame["mark"]["name"].startswith("progress-"), "Search completed before interruption"
                        await send("mark", mark=frame["mark"])
                        break
                print("change: heard search progress before interruption", flush=True)
                continue
            reply = await playback(expect_clear=True)
            transcript = await verify_audio(reply, language)
            passed = re.search(expected, transcript.text, re.I) is not None
            print(f"{scenario_name} turn {number}: matching spoken response={passed}", flush=True)
            if not passed:
                print("Synthetic reply check:", transcript.text[:350], flush=True)
                raise AssertionError("Unexpected response to synthetic phrase")
        await send("stop")
        await ws.wait_closed()
        assert ws.close_code == 1000


async def main():
    url = "ws://127.0.0.1:8013/ws/telephony/exotel"
    if len(sys.argv) == 2:
        if not re.fullmatch(r"[a-z0-9-]+\.trycloudflare\.com", sys.argv[1]):
            raise ValueError("Expected the existing Quick Tunnel hostname")
        url = "wss://" + sys.argv[1] + "/ws/telephony/exotel?sample-rate=16000"
    cfg = Settings()
    voice = telephone_voice(cfg)
    auth = "Basic " + base64.b64encode(("vaani:"+cfg.exotel_ws_secret.get_secret_value()).encode()).decode()
    async with httpx.AsyncClient(base_url="https://api.groq.com/openai/v1/") as client:
        recognize = GroqWhisper(cfg, client)
        for name, turns in [
            ("interrupt",[("What is the capital of France?", "en-IN", "en-IN", "Paris"),
                          ("And what is the capital of Japan?", "en-IN", "en-IN", "Tokyo")]),
            ("gratitude",[("Thank you.", "en-IN", "en-IN", "welcome"),
                         ("Thanks, what is the largest planet?", "en-IN", "en-IN", "Jupiter")]),
            ("switch",[("Switch to Hindi.", "en-IN", "hi-IN", "ठीक|ओके|okay"),
                       ("मेरे एरिया में कोई हॉस्पिटल है क्या?", "hinglish", "hi-IN", "शहर|इलाक|लैंडमार्क"),
                       ("English", "en-IN", "en-IN", r"ok|okay")]),
            ("hospital",[("Find hospitals near me.", "en-IN", "en-IN", "location|city|locality"),
                         ("Katpadi, Vellore.", "en-IN", "en-IN", "mean|confirm|say yes"),
                         ("Yes.", "en-IN", "en-IN", "mapped options include"),
                         ("How far away is the first one?", "en-IN", "en-IN", "distance|kilom|verified"),
                         ("What is the capital of Italy?", "en-IN", "en-IN", "Rome")]),
            ("change",[("Find hospitals near me.", "en-IN", "en-IN", "location|city|locality"),
                       ("Katpadi, Vellore.", "en-IN", "en-IN", "mean|confirm|say yes"),
                       ("Yes.", "en-IN", "en-IN", ""),
                       ("Actually look in Velachery in Chennai instead.", "en-IN", "en-IN", "mean|say yes|confirm"),
                       ("Yes.", "en-IN", "en-IN", "mapped options include")]),
            ("unclear",[("Find hospitals near me.", "en-IN", "en-IN", "location|city|locality"),
                        ("I do not know the name.", "en-IN", "en-IN", "repeat|locality|landmark|district|pin")]),
            ("hospital-hindi",[("Switch to Hindi.", "en-IN", "hi-IN", "ठीक|ओके|okay"),
                               ("मेरे एरिया में कोई हॉस्पिटल है क्या?", "hinglish", "hi-IN", "शहर|इलाक|लैंडमार्क"),
                               ("वेलाचेरी, चेन्नई के पास।", "hinglish", "hi-IN", r"(वेला?\s*[चछ]|velach).*हाँ"),
                               ("हाँ।", "hi-IN", "hi-IN", "नक्शे पर ये अस्पताल मिले|अस्पताल मिले")])]:
            if os.getenv("VAANI_SMOKE_SCENARIO") and name != os.environ["VAANI_SMOKE_SCENARIO"]:
                continue
            prompts = []
            for text, spoken, reply, pattern in turns:
                pcm = await voice(text, spoken, 16000)
                if name == "interrupt" and prompts:
                    # Model a quiet narrow-band channel. Downsample to 8 kHz,
                    # quantize using G.711, then deliver PCM in the carrier format.
                    narrow, _ = audioop.ratecv(pcm,2,1,16000,8000,None)
                    narrow = audioop.ulaw2lin(audioop.lin2ulaw(narrow,2),2)
                    pcm, _ = audioop.ratecv(narrow,2,1,8000,16000,None)
                    pcm = audioop.mul(pcm,2,150/max(1,audioop.rms(pcm,2)))
                prompts.append((pcm, reply, pattern))
            await scenario(url, auth, name, prompts, recognize)


asyncio.run(main())
