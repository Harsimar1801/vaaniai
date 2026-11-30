from functools import cached_property
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True, extra="ignore")

    postgres_host: str = Field(default="postgres", min_length=1)
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = Field(default="vaani", min_length=1)
    postgres_user: str = Field(default="vaani", min_length=1)
    postgres_password: SecretStr
    redis_host: str = Field(default="redis", min_length=1)
    tavily_api_key: SecretStr = SecretStr("")
    phone_profile_secret: SecretStr = SecretStr("")
    exotel_transfer_allowlist: str = ""
    overpass_url: str = ""
    open_meteo_enabled: bool = False
    nominatim_url: str = ""
    osm_user_agent: str = ""
    redis_port: int = Field(default=6379, ge=1, le=65535)
    ai_provider: str = "groq"
    groq_api_key: SecretStr = SecretStr("")
    groq_llm_model: str = "openai/gpt-oss-20b"
    wispr_enabled: bool = True
    wispr_integration_mode: Literal["host_dictation", "disabled"] = "host_dictation"
    telephony_provider: str = ""
    exotel_mode: Literal["diagnostic","mock","ai"] = "diagnostic"
    exotel_ws_secret: SecretStr = SecretStr("")
    exotel_account_sid: str = ""
    azure_speech_key: SecretStr = SecretStr("")
    azure_speech_region: str = ""
    telephony_tts_provider: Literal["espeak-ng","azure-f0"] = "espeak-ng"
    telephone_max_calls: int = Field(default=1, ge=1, le=4)
    telephone_duration: int = Field(default=120, ge=1, le=600)
    telephone_idle: int = Field(default=25, ge=1, le=60)
    telephone_buffer_seconds: int = Field(default=10, ge=1, le=20)
    telephone_turns_per_minute: int = Field(default=5, ge=1, le=8)
    stt_provider: Literal["groq"] = "groq"
    groq_stt_model: str = "whisper-large-v3-turbo"
    groq_fallback_model: str = ""
    groq_timeout_seconds: float = Field(default=25, gt=0, le=45)
    session_idle_seconds: int = Field(default=900, ge=1, le=86400)
    session_absolute_seconds: int = Field(default=3600, ge=1, le=86400)
    probe_timeout_seconds: float = Field(default=2.0, gt=0, le=5)
    cors_origins: list[HttpUrl] = [HttpUrl("http://localhost:3000"), HttpUrl("http://127.0.0.1:3000")]

    @field_validator("telephony_tts_provider", mode="before")
    @classmethod
    def normalize_voice_provider(cls, value):
        return "azure-f0" if value == "azure" else value

    @cached_property
    def database_url(self) -> URL:
        return URL.create("postgresql+asyncpg", username=self.postgres_user,
                          password=self.postgres_password.get_secret_value(), host=self.postgres_host,
                          port=self.postgres_port, database=self.postgres_db)
