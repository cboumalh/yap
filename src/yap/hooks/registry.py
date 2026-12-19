from __future__ import annotations

import inspect
import logging
import threading
from collections.abc import Callable
from typing import Any, Protocol, get_type_hints, runtime_checkable

log = logging.getLogger(__name__)

Callback = Callable[[Any], None]


@runtime_checkable
class HookProvider(Protocol):
    """Something that registers several callbacks at once, sharing its own state."""

    def register(self, hooks: HookRegistry) -> None: ...


class HookRegistry:
    """Callbacks keyed by event class. Not tied to any one owner: anything that
    fires events can keep one.

    A callback gets every event that is an instance of the class it was
    registered for, so registering for a base class gets all its subclasses.
    Callbacks run in registration order. One that raises is logged and skipped.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: list[tuple[type, Callback]] = []

    def add(self, callback: Callback, event_type: type | None = None) -> None:
        event_type = event_type or _event_type_of(callback)
        with self._lock:
            self._entries.append((event_type, callback))

    def emit(self, event: object) -> None:
        with self._lock:
            entries = list(self._entries)
        for event_type, callback in entries:
            if not isinstance(event, event_type):
                continue
            try:
                callback(event)
            except Exception:
                # A side effect failing shouldn't stop whatever fired it.
                log.warning(
                    "hook %r failed on %s", callback, type(event).__name__, exc_info=True
                )


def _event_type_of(callback: Callback) -> type:
    # The type hint on the first parameter: def on_join(event: Joined).
    params = list(inspect.signature(callback).parameters.values())
    if not params:
        raise TypeError(f"hook {callback!r} must take the event as its first parameter")
    hint = get_type_hints(callback).get(params[0].name)
    if not isinstance(hint, type):
        raise TypeError(
            f"can't tell which event {callback!r} handles: give its first parameter "
            f"an event type hint, or pass event_type"
        )
    return hint
