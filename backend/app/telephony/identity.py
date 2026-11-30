"""Contract for a future carrier adapter. No public caller metadata endpoint."""
from dataclasses import dataclass
import hashlib
import hmac
import re
from typing import Protocol


@dataclass(frozen=True)
class CallerMetadata:
    e164: str
    subscriber_verified: bool


class CarrierVerifier(Protocol):
    async def authenticate(self, payload: bytes, signature: str) -> CallerMetadata:
        """Validate carrier signature and replay protection before returning metadata."""


async def verified_profile_identifier(verifier: CarrierVerifier, payload: bytes, signature: str, secret: bytes):
    caller = await verifier.authenticate(payload, signature)
    if not caller.subscriber_verified:
        raise PermissionError("Independent subscriber verification required.")
    if len(secret) < 32 or not re.fullmatch(r"\+[1-9][0-9]{6,14}", caller.e164):
        raise ValueError("Invalid identifier configuration or number.")
    return hmac.new(secret, b"vaani:caller:" + caller.e164.encode(), hashlib.sha256).hexdigest()
