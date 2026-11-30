"""Exotel mono linear16. Python 3.12 is pinned by the backend image."""
import asyncio
import audioop
import base64
import io
import wave
from collections import deque


def decode(payload):
    if not isinstance(payload, str) or len(payload) > 133336:
        raise ValueError("oversized media")
    pcm = base64.b64decode(payload, validate=True)
    if not pcm or len(pcm) % 2 or len(pcm) > 100000:
        raise ValueError("invalid PCM")
    return pcm


class Segments:
    """Operate on 20 ms windows regardless of carrier packet boundaries."""
    def __init__(self, rate, seconds):
        self.rate, self.limit = rate, seconds * 32000
        self.state = None
        self.remainder = bytearray()
        self.pre = deque(maxlen=10)
        self.audio = bytearray()
        self.voiced = self.quiet = 0

    def push(self, pcm):
        converted, self.state = audioop.ratecv(pcm, 2, 1, self.rate, 16000, self.state)
        self.remainder.extend(converted)
        end = len(self.remainder) // 640 * 640
        for offset in range(0, end, 640):
            frame = self.remainder[offset:offset+640]
            loud = audioop.rms(frame, 2) >= 550
            if not self.audio:
                self.pre.append(frame)
                self.voiced = self.voiced + 1 if loud else 0
                if self.voiced < 3:
                    continue
                self.audio.extend(b"".join(self.pre))
                self.pre.clear()
                yield "onset", None
            else:
                self.audio.extend(frame)
            self.quiet = 0 if loud else self.quiet + 1
            if self.quiet >= 30 or len(self.audio) >= self.limit:
                result, self.audio = self.audio, bytearray()
                self.quiet = self.voiced = 0
                yield "utterance", result
        del self.remainder[:end]


async def synthesize(text, language, rate):
    voice = {"hi-IN":"hi", "ta-IN":"ta", "hinglish":"hi"}.get(language,"en")
    proc = await asyncio.create_subprocess_exec("espeak-ng","--stdout","--stdin","-s","155","-v",voice,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try:
        async with asyncio.timeout(6):
            wav, _ = await proc.communicate(text[:900].encode("utf-8"))
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    if proc.returncode:
        raise ValueError("speech synthesis failed")
    with wave.open(io.BytesIO(wav)) as reader:
        if reader.getsampwidth()!=2 or reader.getnchannels()!=1:
            raise ValueError("unsupported voice output")
        pcm, _ = audioop.ratecv(reader.readframes(reader.getnframes()),2,1,reader.getframerate(),rate,None)
        return pcm
