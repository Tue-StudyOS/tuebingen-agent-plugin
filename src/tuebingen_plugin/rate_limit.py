from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock
from time import time


@dataclass
class _Window:
    started_at: float
    count: int


class AttemptLimiter:
    """Small process-local fixed-window limiter for connection attempts."""

    def __init__(
        self,
        *,
        max_attempts: int,
        window_seconds: int,
        clock: Callable[[], float] = time,
    ) -> None:
        self._max_attempts = max_attempts
        self._window_seconds = window_seconds
        self._clock = clock
        self._windows: dict[str, _Window] = {}
        self._lock = Lock()

    def allow(self, key: str) -> bool:
        now = self._clock()
        with self._lock:
            window = self._windows.get(key)
            if window is None or window.started_at + self._window_seconds <= now:
                self._windows[key] = _Window(started_at=now, count=1)
                return True
            if window.count >= self._max_attempts:
                return False
            window.count += 1
            return True

    def clear(self, key: str) -> None:
        with self._lock:
            self._windows.pop(key, None)
