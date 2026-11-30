from typing import Literal

from pydantic import BaseModel


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class Status(BaseModel):
    backend: Literal["connected"] = "connected"
    postgres: Literal["connected", "unavailable"]
    redis: Literal["connected", "unavailable"]
