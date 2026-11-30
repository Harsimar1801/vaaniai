from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, PrivateAttr, Field, StringConstraints, model_validator

from app.search.source import Source

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Language = Literal["en-IN", "hi-IN", "hinglish", "ta-IN"]
MAX_FRAME_BYTES = 64 * 1024


class Envelope(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Message(Envelope):
    role: Literal["user", "assistant"]
    content: Text


class ChatRequest(Envelope):
    _context: str = PrivateAttr(default="")
    previous_generation: UUID | None = None
    played_chars: int = Field(default=0, ge=0, le=100000)
    voice_reply: bool = False
    result_snapshot_id: UUID | None = None
    session_id: UUID
    request_id: UUID
    generation_id: UUID
    language: Language = "en-IN"
    messages: list[Message] = Field(min_length=1, max_length=9)

    @model_validator(mode="after")
    def validate_conversation(self):
        roles = ["user", "assistant"] * (len(self.messages) // 2) + ["user"]
        if [message.role for message in self.messages] != roles:
            raise ValueError("Messages must alternate and end with a user message.")
        if sum(len(message.content) for message in self.messages) > 8000:
            raise ValueError("Conversation exceeds the context limit.")
        return self


class Start(ChatRequest):
    type: Literal["start"]


class Cancel(Envelope):
    type: Literal["cancel"]
    request_id: UUID
    generation_id: UUID


class ChatEvent(Envelope):
    sources: list[Source] | None = None
    profile_command: dict[str, str | None] | None = None
    type: Literal["started", "progress", "profile", "sources", "delta", "done", "cancelled", "error"]
    request_id: UUID | None = None
    generation_id: UUID | None = None
    text: str | None = None
    code: str | None = None
    message: str | None = None
    retry_after: int | None = None


class ProviderStatus(Envelope):
    provider: str
    model: str
    fallback_model: str | None
    status: Literal["available", "unavailable"]
    code: str | None = None
    message: str | None = None
    retry_after: int | None = None
