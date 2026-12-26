import asyncio
from collections import defaultdict

OVERFLOW = None  # sentinel: subscriber fell behind and must re-sync from the DB


class Hub:
    """In-process fan-out of ball messages to every WebSocket subscriber of a match."""

    def __init__(self, queue_size: int = 256):
        self.queue_size = queue_size
        self.subs: dict[str, set[asyncio.Queue]] = defaultdict(set)

    def subscribe(self, match_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=self.queue_size)
        self.subs[match_id].add(q)
        return q

    def unsubscribe(self, match_id: str, q: asyncio.Queue) -> None:
        self.subs[match_id].discard(q)

    def publish(self, match_id: str, msg: dict) -> None:
        for q in list(self.subs[match_id]):
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                while not q.empty():
                    q.get_nowait()
                q.put_nowait(OVERFLOW)

    def count(self, match_id: str) -> int:
        return len(self.subs[match_id])


hub = Hub()
