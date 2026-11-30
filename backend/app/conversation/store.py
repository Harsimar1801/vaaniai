import asyncio
from contextlib import asynccontextmanager
from uuid import uuid4

from anyio import CancelScope

from app.ai.provider import ProviderError
from app.conversation.context import Session

# Redis owns both clocks. A worker lease is fenced by a fresh token on every turn.
CREATE = """
local t = redis.call('TIME')
local deadline = t[1] * 1000 + math.floor(t[2] / 1000) + ARGV[3] * 1000
redis.call('HSET', KEYS[1], 'body', ARGV[1], 'deadline', deadline)
redis.call('EXPIRE', KEYS[1], math.min(ARGV[2], ARGV[3]))
return 1
"""
READ = """
local body = redis.call('HGET', KEYS[1], 'body')
if not body then return false end
local deadline = tonumber(redis.call('HGET', KEYS[1], 'deadline'))
local t = redis.call('TIME')
local now = t[1] * 1000 + math.floor(t[2] / 1000)
redis.call('PEXPIREAT', KEYS[1], math.min(deadline, now + ARGV[1] * 1000))
if deadline <= now then return false end
return body
"""
COMMIT = """
if redis.call('GET', KEYS[2]) ~= ARGV[1] or redis.call('EXISTS', KEYS[1]) == 0 then return 0 end
redis.call('HSET', KEYS[1], 'body', ARGV[2])
return 1
"""
LOCATION_UPDATE = """
if redis.call('HGET', KEYS[1], 'body') ~= ARGV[1] then return 0 end
redis.call('HSET', KEYS[1], 'body', ARGV[2])
redis.call('DEL', KEYS[2])
return 1
"""
RELEASE = """
if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('DEL', KEYS[1]) end
return 0
"""


class Sessions:
    def __init__(self, redis, settings):
        self.redis = redis
        self.settings = settings
        self.cleanup = {}

    def on_end(self, session_id, callback):
        listeners = self.cleanup.setdefault(session_id, set())
        listeners.add(callback)

        def unsubscribe():
            listeners.discard(callback)
            if not listeners and self.cleanup.get(session_id) is listeners:
                del self.cleanup[session_id]

        return unsubscribe

    async def create(self, language):
        session = Session(language=language)
        await self.redis.eval(CREATE, 1, f"call:{session.session_id}", session.model_dump_json(),
                              self.settings.session_idle_seconds, self.settings.session_absolute_seconds)
        return session

    async def get(self, session_id):
        raw = await self.redis.eval(READ, 1, f"call:{session_id}", self.settings.session_idle_seconds)
        if not raw:
            raise ProviderError("session_ended", "This call has ended or expired. Start a new call.")
        return Session.model_validate_json(raw)

    async def end(self, session_id):
        await self.redis.delete(f"connection:{session_id}", f"call:{session_id}", f"call:{session_id}:lock", f"chat:quota:{session_id}", f"voice:quota:{session_id}")

        for callback in self.cleanup.pop(session_id, ()):
            callback()

    async def ensure_owner(self, session_id, token):
        if await self.redis.get(f"call:{session_id}:lock") != token.encode():
            raise ProviderError("stale_turn", "This response was interrupted by a session update.")

    async def update_location(self, session_id, expected, edit):
        key = f"call:{session_id}"
        for _ in range(5):
            raw = await self.redis.eval(READ, 1, key, self.settings.session_idle_seconds)
            if not raw:
                raise ProviderError("session_ended", "This call has ended or expired.")
            session = Session.model_validate_json(raw)
            if session.context.location.revision != expected:
                break
            location, label = edit(session.context.location, session.context.task.location)
            session.context.set_location(location, label)
            if await self.redis.eval(LOCATION_UPDATE, 2, key, key + ":lock", raw, session.model_dump_json()):
                return session.context.location
        raise ProviderError("stale_location", "Location changed. Review the current location and try again.")

    async def checkpoint(self, session, token):
        key = f"call:{session.session_id}"
        if not await self.redis.eval(COMMIT, 2, key, key + ":lock", token, session.model_dump_json()):
            raise ProviderError("session_ended", "The turn was interrupted or ended.")

    async def release(self, session_id, token):
        await self.redis.eval(RELEASE, 1, f"call:{session_id}:lock", token)

    @asynccontextmanager
    async def turn(self, session_id, token=None):
        key = f"call:{session_id}"
        lock = key + ":lock"
        token = token or str(uuid4())
        if not await self.redis.set(lock, token, nx=True, ex=100):
            raise ProviderError("busy", "A response is already in progress for this call.")
        task = asyncio.current_task()

        def cancel_turn():
            if task is not asyncio.current_task() and not task.cancelling():
                task.cancel()

        unsubscribe = self.on_end(session_id, cancel_turn)
        try:
            session = await self.get(session_id)
            yield session
            if not await self.redis.eval(COMMIT, 2, key, lock, token, session.model_dump_json()):
                raise ProviderError("session_ended", "This call expired or ended during the response.")
        finally:
            unsubscribe()
            with CancelScope(shield=True):
                await self.redis.eval(RELEASE, 1, lock, token)
