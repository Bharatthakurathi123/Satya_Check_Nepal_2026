import asyncio
import json


def sse_format(event: dict) -> str:
    return f"data: {json.dumps(event, default=str)}\n\n"


class EventEmitter:
    """Bridges sync/async pipeline code to an SSE event queue."""

    def __init__(self, queue: asyncio.Queue, loop: asyncio.AbstractEventLoop):
        self.queue = queue
        self.loop = loop

    async def emit(self, type_: str, **data):
        await self.queue.put({"type": type_, **data})

    def emit_sync(self, type_: str, **data):
        # Safe to call from the event-loop thread (fast, synchronous pipeline steps).
        self.queue.put_nowait({"type": type_, **data})

    def emit_threadsafe(self, type_: str, **data):
        # Safe to call from a worker thread (e.g. inside run_in_executor).
        self.loop.call_soon_threadsafe(self.queue.put_nowait, {"type": type_, **data})
