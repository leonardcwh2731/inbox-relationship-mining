"""Header-only scan: turn messages and events into per-address evidence.

The scan reads From/To/Cc/Date plus the bulk-mail markers, and attendee lists
from calendar events. It keeps counts and dates per address, never content.
"""

from __future__ import annotations

from typing import Dict, Iterable, Set

from .filters import MEETING_ATTENDEE_CAP, has_bulk_markers, is_blast_message
from .models import AddressEvidence, CalendarEvent, MessageHeader, ScanStats


def _evidence(book: Dict[str, AddressEvidence], email: str) -> AddressEvidence:
    if email not in book:
        book[email] = AddressEvidence(email=email)
    return book[email]


def scan_messages(
    messages: Iterable[MessageHeader],
    client_addresses: Set[str],
    book: Dict[str, AddressEvidence],
    stats: ScanStats,
) -> None:
    """Fold message headers into ``book``.

    Rules applied per message:
    - Drafts are skipped entirely. A drafted email was never sent, so it is not
      evidence of anything, even though it carries the same headers as a send.
    - A message over the recipient cap is a blast. Everyone on it is recorded as
      "seen on a blast" and nothing else, so it can never create a relationship.
    - "Client wrote to them" counts only the real To line. Being copied is not
      being written to.
    """
    for msg in messages:
        if msg.is_draft:
            stats.drafts_excluded += 1
            # Register the addresses so the report can say "only ever in a draft",
            # but record no activity for them.
            for addr in msg.to + msg.cc:
                if addr.email not in client_addresses:
                    _evidence(book, addr.email)
            continue
        stats.messages_scanned += 1
        sender = msg.sender
        blast = is_blast_message(msg)
        if blast:
            stats.blast_messages += 1
        client_sent = sender is not None and sender.email in client_addresses
        to_emails = {a.email for a in msg.to}

        participants = ([sender] if sender else []) + msg.to + msg.cc
        for addr in participants:
            if addr.email in client_addresses:
                continue
            ev = _evidence(book, addr.email)
            if addr.display_name:
                ev.names_seen[addr.display_name] += 1
            if blast:
                ev.blast_appearances += 1
                continue
            ev.touch(msg.date)
            if sender is not None and addr.email == sender.email:
                ev.messages_from_contact += 1
                if has_bulk_markers(msg):
                    ev.bulk_messages_from_contact += 1
            elif client_sent and addr.email in to_emails:
                ev.client_wrote_to += 1
            elif addr.email not in to_emails:
                ev.cc_only_appearances += 1


def scan_events(
    events: Iterable[CalendarEvent],
    client_addresses: Set[str],
    book: Dict[str, AddressEvidence],
    stats: ScanStats,
) -> None:
    """Fold calendar attendees into ``book``. Cancelled events are skipped.

    An event with more attendees than the cap is a seminar or all-hands, so it
    counts as a large meeting, which is never enough on its own.
    """
    for event in events:
        if event.is_cancelled:
            stats.events_cancelled += 1
            continue
        stats.events_scanned += 1
        small = len(event.attendees) <= MEETING_ATTENDEE_CAP
        if not small:
            stats.large_events += 1
        for addr in event.attendees:
            if addr.email in client_addresses:
                continue
            ev = _evidence(book, addr.email)
            if addr.display_name:
                ev.names_seen[addr.display_name] += 1
            if small:
                ev.small_meetings += 1
                ev.touch(event.start)
            else:
                ev.large_meetings += 1
