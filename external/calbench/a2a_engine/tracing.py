"""Local JSON tracing helpers — no Firestore, no network."""

import threading
from typing import Any

from a2a_engine.schemas import GameEvent


class EventLog:
    """Thread-safe in-memory event accumulator."""

    def __init__(self) -> None:
        self._events: list[GameEvent] = []
        self._lock = threading.Lock()

    def append(self, type: str, data: dict[str, Any] | None = None, **extra) -> GameEvent:
        ev = GameEvent(type=type, data=data or {}, **extra)
        with self._lock:
            self._events.append(ev)
        return ev

    def all(self) -> list[GameEvent]:
        with self._lock:
            return list(self._events)
