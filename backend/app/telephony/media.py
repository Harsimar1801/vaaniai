"""Exotel mono linear16. Python 3.12 is pinned by the backend image."""
import asyncio
import audioop
import base64
import binascii
import io
import wave
from collections import deque
from math import sqrt


class TrafficBudget:
    """Per-stream token buckets for events and decoded mono PCM bytes."""
    def __init__(self, rate, now):
        self.byte_rate = rate * 2 * 1.25
        self.byte_cap = max(100000, self.byte_rate * 3)
        self.bytes = self.byte_cap
        self.events = 300
        self.last = now

    def charge(self, now, size=None):
        elapsed = max(0, now - self.last)
        self.last = now
        self.events = min(300, self.events + elapsed * 100) - (size is None)
        self.bytes = min(self.byte_cap, self.bytes + elapsed * self.byte_rate) - (size or 0)
        if self.events < 0 or self.bytes < 0:
            raise ValueError("frame limit")


class PlaybackReference:
    """Short decimated reference of outbound audio for correlated echo only."""
    def __init__(self, rate):
        self.rate = rate
        self.frames = deque(maxlen=50)

    def remember(self, pcm):
        width = self.rate // 50 * 2
        for start in range(0, len(pcm)-width+1, width):
            frame = pcm[start:start+width]
            sig = self.signature(frame)
            if sig:
                self.frames.append(sig)

    @staticmethod
    def signature(frame):
        samples = memoryview(frame).cast('h')
        values = tuple(samples[i*len(samples)//32] for i in range(32))
        mean = sum(values)/32
        centered = [v-mean for v in values]
        norm = sqrt(sum(v*v for v in centered))
        return tuple(v/norm for v in centered) if norm > 100 else None

    def matches(self, frame):
        sig = self.signature(frame)
        return bool(sig and any(abs(sum(x*y for x,y in zip(sig, ref))) > .92 for ref in self.frames))


def decode(payload):
    if not isinstance(payload, str) or len(payload) > 133336:
        raise ValueError("oversized media")
    try:
        pcm = base64.b64decode(payload, validate=True)
    except binascii.Error as exc:
        raise ValueError("invalid base64") from exc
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
        self.floor = 35.0
        self.frames = self.silent = self.echo = self.onsets = 0
        self.peak = self.max_rms = 0

    def push(self, pcm, *, silence_frames=30, playback=None):
        converted, self.state = audioop.ratecv(pcm, 2, 1, self.rate, 16000, self.state)
        self.remainder.extend(converted)
        end = len(self.remainder) // 640 * 640
        for offset in range(0, end, 640):
            frame = self.remainder[offset:offset+640]
            rms = audioop.rms(frame, 2)
            self.frames += 1
            self.peak = max(self.peak, audioop.max(frame, 2))
            self.max_rms = max(self.max_rms, rms)
            # Hysteresis keeps quiet syllables after onset. Track the background
            # only outside voiced frames so speech cannot raise its own gate.
            threshold = max(80, self.floor * (1.8 if self.audio else 3))
            loud = rms >= threshold
            if loud and playback and playback.matches(frame):
                frame = bytes(len(frame))
                loud = False
                self.echo += 1
            elif not self.audio and not loud:
                self.floor += .05 * (rms-self.floor)
            self.silent += not loud
            if not self.audio:
                self.pre.append(frame)
                self.voiced = self.voiced + 1 if loud else 0
                if self.voiced < 3:
                    continue
                self.audio.extend(b"".join(self.pre))
                self.pre.clear()
                self.onsets += 1
                yield "onset", None
            else:
                self.audio.extend(frame)
            self.quiet = 0 if loud else self.quiet + 1
            if self.quiet >= silence_frames or len(self.audio) >= self.limit:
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
