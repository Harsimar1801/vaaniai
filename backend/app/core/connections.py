import asyncio
from collections.abc import Awaitable

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config.settings import Settings
from app.core.logging import logger


class Connections:
    def __init__(self, settings: Settings):
        self.timeout = settings.probe_timeout_seconds
        self.db = create_async_engine(settings.database_url, pool_pre_ping=True, hide_parameters=True,
                                      connect_args={"timeout": self.timeout})
        self.redis = Redis(host=settings.redis_host, port=settings.redis_port,
                           socket_connect_timeout=self.timeout, socket_timeout=self.timeout)

    async def postgres_ping(self) -> bool:
        async with self.db.connect() as connection:
            return await connection.scalar(text("SELECT 1")) == 1

    async def redis_ping(self) -> bool:
        return bool(await self.redis.ping())

    async def available(self, check: Awaitable[bool], service: str) -> bool:
        try:
            return await asyncio.wait_for(check, self.timeout)
        except Exception:
            logger.warning("%s_probe_failed", service)
            return False

    async def close(self):
        await self.redis.aclose()
        await self.db.dispose()
