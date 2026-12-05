from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import RLock
from types import MappingProxyType
from typing import Any, Callable, Dict, Mapping
from uuid import uuid4


@dataclass(frozen=True)
class Event:
    name: str
    payload: Mapping[str, Any] = field(default_factory=dict)
    event_id: str = field(default_factory=lambda: str(uuid4()))
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self):
        if not self.name or not self.name.strip():
            raise ValueError("event name must not be empty")
        object.__setattr__(self, "payload", MappingProxyType(dict(self.payload)))


class EventBus:
    def __init__(self):
        self._handlers: Dict[str, list] = {}
        self._lock = RLock()

    def subscribe(self, event_name: str, handler: Callable[[Event], None]):
        if not event_name or not event_name.strip():
            raise ValueError("event name must not be empty")
        if not callable(handler):
            raise TypeError("handler must be callable")
        registration = object()
        with self._lock:
            self._handlers.setdefault(event_name, []).append((registration, handler))

        def unsubscribe():
            with self._lock:
                handlers = self._handlers.get(event_name, [])
                for index, (registered_token, _registered_handler) in enumerate(handlers):
                    if registered_token is registration:
                        handlers.pop(index)
                        break
                if not handlers:
                    self._handlers.pop(event_name, None)

        return unsubscribe

    def publish(self, event):
        if isinstance(event, str):
            event = Event(name=event)
        if not isinstance(event, Event):
            raise TypeError("event must be an Event or event name")
        with self._lock:
            handlers = tuple(
                handler for _registration, handler in self._handlers.get(event.name, ())
            )
        for handler in handlers:
            handler(event)
        return event
