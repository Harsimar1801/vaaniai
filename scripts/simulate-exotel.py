"""Run inside the telephone container via stdin. Defaults to loopback; accepts an explicit Quick Tunnel host."""
import asyncio
import base64
import json
import os
import re
import sys
from uuid import uuid4

from websockets.asyncio.client import connect


async def main():
    auth = base64.b64encode(("vaani:"+os.environ["EXOTEL_WS_SECRET"]).encode()).decode()
    sid = uuid4().hex
    url = "ws://127.0.0.1:8013/ws/telephony/exotel"
    if len(sys.argv)>1:
        host=sys.argv[1]
        if not re.fullmatch(r"[a-z0-9-]+\.trycloudflare\.com",host):
            raise ValueError("Expected your Quick Tunnel hostname")
        url="wss://"+host+"/ws/telephony/exotel"
    async with asyncio.timeout(15), connect(url,additional_headers={"Authorization":"Basic "+auth}) as ws:
        await ws.send(json.dumps({"event":"connected"}))
        await ws.send(json.dumps({"event":"start","sequence_number":"1","stream_sid":sid,"start":{
            "call_sid":"synthetic","stream_sid":sid,"account_sid":os.getenv("EXOTEL_ACCOUNT_SID",""),
            "media_format":{"encoding":"audio/x-raw","sample_rate":"16000","bit_rate":"16"}}}))
        await ws.send(json.dumps({"event":"media","stream_sid":sid,"sequence_number":2,
            "media":{"chunk":1,"timestamp":"0","payload":base64.b64encode(bytes(3200)).decode()}}))
        samples = 0
        signal = False
        while True:
            frame = json.loads(await ws.recv())
            assert frame["stream_sid"]==sid
            if frame["event"]=="mark":
                break
            assert frame["event"]=="media"
            pcm = base64.b64decode(frame["media"]["payload"],validate=True)
            assert len(pcm)==3200
            signal |= any(pcm)
            samples += len(pcm)//2
        assert signal
        await ws.send(json.dumps({**frame,"sequence_number":3}))
        await ws.send(json.dumps({"event":"stop","sequence_number":4,"stream_sid":sid,
            "stop":{"call_sid":"synthetic","reason":"callended"}}))
        print(f"Synthetic client received {samples} samples of generated greeting at 16000 Hz.")


asyncio.run(main())
