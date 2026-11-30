import asyncio
from uuid import uuid4


class GenerationOwner:
    """Socket-local ownership for recognition, model and future search operations."""

    def __init__(self):
        self.token = ""
        self.task = None
        self.retired = set()

    def start(self, run):
        self.token = str(uuid4())
        self.task = asyncio.create_task(run(self.token))

    def invalidate(self):
        token, self.token = self.token, ""
        task, self.task = self.task, None
        if task and not task.done():
            task.cancel()
            self.retired.add(task)
            task.add_done_callback(self.retired.discard)
        return token

    async def result(self, token, operation):
        value = await operation
        if token != self.token:
            raise asyncio.CancelledError
        return value
