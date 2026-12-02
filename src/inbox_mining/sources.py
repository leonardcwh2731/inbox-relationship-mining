"""Read-only mailbox and calendar interfaces, plus fixture adapters.

The scan talks to these Protocols only. ``FixtureMailSource`` and
``FixtureCalendarSource`` read the synthetic JSON in ``data/sample``.
The real adapters live in ``inbox_mining.adapters`` (Gmail API, Google
Calendar API). The Gmail adapter asks for ``format=metadata`` with an explicit
header allow-list, so a message body is never transferred, let alone stored.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator, Protocol

from .models import ALLOWED_HEADERS, CalendarEvent, MessageHeader, parse_one


class MailSource(Protocol):
    """Yields message headers for one mailbox. Implementations must never return bodies."""

    def iter_headers(self) -> Iterable[MessageHeader]: ...


class CalendarSource(Protocol):
    """Yields calendar events with their attendee lists."""

    def iter_events(self) -> Iterable[CalendarEvent]: ...


def _dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)


def message_from_dict(raw: dict) -> MessageHeader:
    """Build a MessageHeader, silently dropping any header not on the allow-list."""
    headers = {k: v for k, v in (raw.get("headers") or {}).items() if k in ALLOWED_HEADERS}
    return MessageHeader(
        id=raw["id"],
        thread_id=raw.get("thread_id", raw["id"]),
        date=_dt(raw["date"]),
        headers=headers,
        labels=list(raw.get("labels") or []),
    )


def event_from_dict(raw: dict) -> CalendarEvent:
    """Build a CalendarEvent from a fixture or API dict."""
    attendees = []
    for att in raw.get("attendees") or []:
        addr = parse_one(f'"{att.get("displayName", "")}" <{att.get("email", "")}>')
        if addr:
            attendees.append(addr)
    return CalendarEvent(
        id=raw["id"],
        start=_dt(raw["start"]),
        attendees=attendees,
        status=raw.get("status", "confirmed"),
    )


class FixtureMailSource:
    """Mail source backed by a JSON list of message-header dicts."""

    def __init__(self, path: Path) -> None:
        self._rows = json.loads(Path(path).read_text())

    def iter_headers(self) -> Iterator[MessageHeader]:
        for row in self._rows:
            yield message_from_dict(row)


class FixtureCalendarSource:
    """Calendar source backed by a JSON list of event dicts."""

    def __init__(self, path: Path) -> None:
        self._rows = json.loads(Path(path).read_text())

    def iter_events(self) -> Iterator[CalendarEvent]:
        for row in self._rows:
            yield event_from_dict(row)


def load_fixture_sources(sample_dir: Path) -> tuple[FixtureMailSource, FixtureCalendarSource]:
    """Convenience loader for ``data/sample``."""
    sample_dir = Path(sample_dir)
    return (
        FixtureMailSource(sample_dir / "messages.json"),
        FixtureCalendarSource(sample_dir / "events.json"),
    )

