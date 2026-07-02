from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

logger = logging.getLogger(__name__)

SENSITIVE_KEYS = frozenset({
    "token", "secret", "email", "password", "passwd",
    "key", "api_key", "apikey", "storage_key",
    "signed_url", "signedurl", "provider_url",
    "credential", "auth_token", "access_token", "refresh_token",
    "private_key", "secret_key",
})


def sanitize(payload: dict) -> dict:
    return {k: v for k, v in payload.items() if k.lower() not in SENSITIVE_KEYS}


@dataclass
class Event:
    event_type: str
    timestamp: datetime
    payload: dict[str, Any]


class EventPublisher:
    def __init__(self):
        self._subscribers: dict[str, list[Callable]] = {}

    def subscribe(self, event_type: str, handler: Callable):
        self._subscribers.setdefault(event_type, []).append(handler)

    def publish(self, event_type: str, payload: dict):
        event = Event(
            event_type=event_type,
            timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
            payload=sanitize(payload),
        )
        logger.info("Event: %s", event_type)
        for handler in self._subscribers.get(event_type, []):
            try:
                handler(event)
            except Exception:
                logger.exception("Event handler failed for %s", event_type)


publisher = EventPublisher()
