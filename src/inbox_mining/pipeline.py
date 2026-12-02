"""End-to-end: scan headers -> screen addresses -> dedupe people -> report."""

from __future__ import annotations

from collections import Counter
from typing import Dict, Iterable, Optional

from .dedupe import merge_people
from .judge import AddressJudge
from .models import AddressEvidence, MiningResult, ScanStats
from .scanner import scan_events, scan_messages
from .screen import JUDGED, rejection_reason
from .sources import CalendarSource, MailSource


def mine_relationships(
    client_addresses: Iterable[str],
    mail: MailSource,
    calendar: Optional[CalendarSource] = None,
    judge: Optional[AddressJudge] = None,
) -> MiningResult:
    """Build a clean relationship list for one client.

    ``client_addresses`` are the client's own mailbox addresses; their domains
    mark internal colleagues. ``judge`` is an optional second opinion that can
    only remove addresses the rules kept.
    """
    own = {a.strip().lower() for a in client_addresses if a}
    own_domains = {a.rsplit("@", 1)[-1] for a in own}
    stats = ScanStats()
    book: Dict[str, AddressEvidence] = {}

    scan_messages(mail.iter_headers(), own, book, stats)
    if calendar is not None:
        scan_events(calendar.iter_events(), own, book, stats)
    stats.addresses_seen = len(book)

    rejections: Counter = Counter()
    survivors = []
    for ev in book.values():
        reason = rejection_reason(ev, own_domains)
        if reason:
            rejections[reason] += 1
        else:
            survivors.append(ev)

    if judge is not None and survivors:
        flagged = judge.not_people(ev.email for ev in survivors)
        if flagged:
            rejections[JUDGED] += len(flagged)
            survivors = [ev for ev in survivors if ev.email not in flagged]

    people, merged = merge_people(survivors)
    return MiningResult(relationships=people, rejections=rejections, stats=stats,
                        merged_addresses=merged)
