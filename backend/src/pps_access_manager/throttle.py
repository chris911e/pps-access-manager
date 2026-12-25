import time
from collections import deque
from threading import Lock


class LoginThrottle:
    """Blocks further login attempts after too many failures.

    Kept in memory: each server process counts on its own, and a restart clears it.
    """

    def __init__(self, max_failures: int = 10, window: float = 15 * 60, max_keys: int = 10_000):
        self.max_failures = max_failures
        self.window = window
        self.max_keys = max_keys
        self._failures: dict[str, deque[float]] = {}
        self._lock = Lock()

    def retry_after(self, key: str) -> int:
        """Seconds until another attempt is allowed; 0 if it is allowed now."""
        now = time.monotonic()
        with self._lock:
            failures = self._failures.get(key)
            while failures and failures[0] <= now - self.window:
                failures.popleft()
            if not failures or len(failures) < self.max_failures:
                return 0
            return int(failures[0] + self.window - now) + 1

    def record_failure(self, key: str) -> None:
        with self._lock:
            # Re-inserting keeps the dict ordered by latest failure, so the oldest go first.
            failures = self._failures.pop(key, None) or deque(maxlen=self.max_failures)
            failures.append(time.monotonic())
            self._failures[key] = failures
            while len(self._failures) > self.max_keys:
                del self._failures[next(iter(self._failures))]

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


login_throttle = LoginThrottle()
