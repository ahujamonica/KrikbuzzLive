import time
from collections import deque


class SlidingWindowLimiter:
    """Per-key sliding-window limiter; idle keys are swept so memory stays bounded by active users."""

    def __init__(self, limit: int, window: float, sweep_every: int = 500):
        self.limit, self.window, self.sweep_every = limit, window, sweep_every
        self.hits: dict[str, deque] = {}
        self.calls = 0

    def _sweep(self, now: float) -> None:
        for key in [k for k, q in self.hits.items() if not q or now - q[-1] > self.window]:
            del self.hits[key]

    def hit(self, key: str) -> bool:
        """Records an attempt; returns False when the key is over its limit."""
        now = time.monotonic()
        self.calls += 1
        if self.calls % self.sweep_every == 0:
            self._sweep(now)
        q = self.hits.setdefault(key, deque())
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True
