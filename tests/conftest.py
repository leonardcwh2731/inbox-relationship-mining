"""Small builders so each test states its mailbox in a few lines."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

import pytest

from inbox_mining.models import CalendarEvent, MessageHeader, parse_one

CLIENT = "client@studio.example.com"


class ListMail:
    def __init__(self, messages: List[MessageHeader]) -> None:
        self.messages = messages

    def iter_headers(self):
        return iter(self.messages)


class ListCalendar:
    def __init__(self, events: List[CalendarEvent]) -> None:
        self.events = events

    def iter_events(self):
        return iter(self.events)


_counter = {"n": 0}


def msg(
    sender: str,
    to: List[str],
    cc: Optional[List[str]] = None,
    when: str = "2024-03-01",
    labels: Optional[List[str]] = None,
    thread: Optional[str] = None,
    **extra: str,
) -> MessageHeader:
    _counter["n"] += 1
    headers = {"From": sender, "To": ", ".join(to)}
    if cc:
        headers["Cc"] = ", ".join(cc)
    headers.update({k.replace("_", "-"): v for k, v in extra.items()})
    mid = f"m{_counter['n']}"
    return MessageHeader(id=mid, thread_id=thread or mid, date=datetime.fromisoformat(when),
                         headers=headers, labels=labels or ["INBOX"])


def event(attendees: List[str], when: str = "2024-03-01", status: str = "confirmed"):
    return CalendarEvent(id=f"e-{when}-{len(attendees)}", start=datetime.fromisoformat(when),
                         attendees=[parse_one(a) for a in attendees], status=status)


def crowd(n: int, domain: str = "crowd.example.com") -> List[str]:
    return [f"person{i}.crowd{i}@{domain}" for i in range(n)]


@pytest.fixture
def client() -> str:
    return CLIENT
