import math
import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, per_session, total, window=60, clock=time.monotonic):
        self.per_session = per_session
        self.total = total
        self.window = window
        self.clock = clock
        self.lock = threading.Lock()
        self.sessions = defaultdict(deque)
        self.global_events = deque()
        self.next_cleanup = 0

    def _expire(self, events, now):
        while events and events[0] <= now - self.window:
            events.popleft()

    def allow(self, session):
        with self.lock:
            now = self.clock()
            self._expire(self.global_events, now)
            if now >= self.next_cleanup:
                for key, events in list(self.sessions.items()):
                    self._expire(events, now)
                    if not events:
                        del self.sessions[key]
                self.next_cleanup = now + self.window
            if len(self.global_events) >= self.total:
                return max(1, math.ceil(self.global_events[0] + self.window - now))
            events = self.sessions[session]
            self._expire(events, now)
            if len(events) >= self.per_session:
                return max(1, math.ceil(events[0] + self.window - now))
            events.append(now)
            self.global_events.append(now)
            return 0
