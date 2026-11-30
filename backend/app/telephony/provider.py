"""PSTN integration boundary. No implementation is registered in the application."""
from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from app.telephony.identity import CallerMetadata


class CallState(StrEnum):
    INCOMING = "incoming"
    RINGING = "ringing"
    CONNECTED = "connected"
    BUSY = "busy"
    UNANSWERED = "unanswered"
    INVALID_DESTINATION = "invalid_destination"
    FAILED = "failed"
    DISCONNECTED = "disconnected"


@dataclass(frozen=True)
class CarrierEvent:
    event_id: str
    call_id: str
    state: CallState
    caller: CallerMetadata | None = field(default=None, repr=False)
    leg_id: str | None = None


class TelephoneProvider(Protocol):
    async def verify_event(self, *, url: str, headers: Mapping[str, str], body: bytes) -> CarrierEvent:
        """Authenticate the original request and reject stale or replayed events before returning metadata."""
        ...

    def incoming_audio(self, call_id: str) -> AsyncIterator[bytes]:
        """Yield bounded mono signed little-endian PCM16 frames at 16 kHz after carrier decoding."""
        ...

    async def play(self, call_id: str, pcm16: bytes) -> None:
        """Encode bounded 16 kHz server-synthesized speech for the active call."""
        ...

    async def status(self, call_id: str) -> CallState: ...
    async def terminate(self, call_id: str) -> None: ...


class InterruptiblePlayback(Protocol):
    async def clear_playback(self, call_id: str) -> None: ...


@dataclass(frozen=True)
class BridgeSelection:
    session_id: UUID
    result_snapshot: UUID
    business_id: str
    confirmation_token: str = field(repr=False)


class BridgeProvider(Protocol):
    async def bridge(self, call_id: str, selection: BridgeSelection) -> str:
        """Consume a PSTN-specific confirmation, recheck policy and return the new leg ID.

        Resolve the number from the current sourced listing. A leg ID confirms initiation only.
        """
        ...
