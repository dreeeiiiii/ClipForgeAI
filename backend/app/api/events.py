import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable

from app.ports.events import EventStore


def frame(event_type: str, payload: object, sequence: int | None = None) -> str:
    prefix = f"id: {sequence}\n" if sequence is not None else ""
    return (
        prefix
        + f"event: {event_type}\ndata: {json.dumps(payload, separators=(',', ':'))}\n\n"
    )


async def stream_events(
    store: EventStore,
    after: int | None,
    disconnected: Callable[[], Awaitable[bool]],
    *,
    poll_seconds: float = 1,
) -> AsyncIterator[str]:
    snapshot = await asyncio.to_thread(store.snapshot)
    cursor = min(after, snapshot.sequence) if after is not None else snapshot.sequence
    # On resume the snapshot has no ID, so it cannot advance past unreplayed events.
    yield frame(
        "job_snapshot",
        snapshot.model_dump(),
        snapshot.sequence if after is None else None,
    )
    idle = 0.0
    while not await disconnected():
        events = await asyncio.to_thread(store.after, cursor)
        for event in events:
            yield frame(event.type, event.payload, event.sequence)
            cursor = event.sequence
        if events:
            idle = 0
            continue
        await asyncio.sleep(poll_seconds)
        idle += poll_seconds
        if idle >= 15:
            yield ": keep-alive\n\n"
            idle = 0
