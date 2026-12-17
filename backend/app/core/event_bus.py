"""Lightweight in-process domain event bus for cross-module decoupling."""

from collections import defaultdict
from collections.abc import Callable
from typing import Any
from pydantic import BaseModel


EventHandler = Callable[[BaseModel], Any]


class DomainEventBus:
    """Synchronous/in-process pub-sub bus storing recent events for traceability."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[EventHandler]] = defaultdict(list)
        self.published_log: list[dict[str, Any]] = []

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        if handler not in self._subscribers[event_type]:
            self._subscribers[event_type].append(handler)

    def publish(self, event: BaseModel) -> None:
        event_type = getattr(event, "event_type", event.__class__.__name__)
        self.published_log.append(event.model_dump(mode="json"))
        for handler in self._subscribers.get(event_type, []):
            handler(event)

    def clear_subscribers(self) -> None:
        self._subscribers.clear()
        self.published_log.clear()


event_bus = DomainEventBus()
