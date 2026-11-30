"""Event bus and /events WebSocket hub (R16.1, R16.2)."""
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from dovetail.domain.events import RunEvent


class EventBus:
    """Callable as an EventEmitter; safe to call from worker threads."""

    def __init__(self) -> None:
        self._clients: set[asyncio.Queue[RunEvent]] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def __call__(self, event: RunEvent) -> None:
        # No loop yet means no client has ever connected, so nobody to notify.
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self._fan_out, event)

    def _fan_out(self, event: RunEvent) -> None:
        for q in self._clients:
            q.put_nowait(event)

    def subscribe(self) -> asyncio.Queue[RunEvent]:
        """Register a client queue. Must be called on the event loop thread."""
        self._loop = asyncio.get_running_loop()
        q: asyncio.Queue[RunEvent] = asyncio.Queue()
        self._clients.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[RunEvent]) -> None:
        self._clients.discard(q)


def make_events_router(bus: EventBus) -> APIRouter:
    router = APIRouter()

    @router.websocket("/events")
    async def events(ws: WebSocket) -> None:
        await ws.accept()
        q = bus.subscribe()
        try:
            while True:
                await ws.send_text((await q.get()).model_dump_json())
        except WebSocketDisconnect:
            pass
        finally:
            bus.unsubscribe(q)

    return router
