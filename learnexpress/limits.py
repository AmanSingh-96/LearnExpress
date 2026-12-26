"""A token bucket for every visitor, so one person cannot use up the free AI quota.

Think of a bucket that holds BURST tokens. Every AI call takes one, and tokens drip back at a
steady rate. Short bursts are fine, constant hammering is not. When the bucket is empty the app
does not show an error: the rule reader answers instead of the AI.
"""
import threading
import time


class Bucket:
    def __init__(self, burst, per_minute, clock=time.monotonic):
        self.burst, self.rate, self.clock = burst, per_minute / 60.0, clock
        self._visitors, self._lock = {}, threading.Lock()

    def allow(self, visitor):
        """Take one token. False means: not now."""
        with self._lock:
            now = self.clock()
            tokens, last = self._visitors.get(visitor, (self.burst, now))
            tokens = min(self.burst, tokens + (now - last) * self.rate)
            allowed = tokens >= 1
            self._visitors[visitor] = (tokens - 1 if allowed else tokens, now)
            if len(self._visitors) > 5000:  # forget visitors whose bucket is full again
                full = self.burst / max(self.rate, 1e-9)
                self._visitors = {v: (t, at) for v, (t, at) in self._visitors.items() if now - at < full}
            return allowed
