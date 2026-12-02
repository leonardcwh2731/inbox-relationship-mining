"""End-to-end: scan headers -> screen addresses -> dedupe people -> report."""

from __future__ import annotations

from collections import Counter
from typing import Dict, Iterable, Optional

from .dedupe import merge_people
from .filters import FREE_MAIL_DOMAINS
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
    free_mail_domains: Optional[Iterable[str]] = None,
) -> MiningResult:
    """Build a clean relationship list for one client.

    ``client_addresses`` are the client's own mailbox addresses; their domains
    mark internal colleagues. ``judge`` is an optional second opinion that can
    only remove addresses the rules kept. ``free_mail_domains`` replaces the
    default consumer/ISP domain list (useful for a regional list, or for tests).
    """
    own = {a.strip().lower() for a in client_addresses if a}
    own_domains = {a.rsplit("@", 1)[-1] for a in own}
    free_mail = (
        frozenset(d.lower() for d in free_mail_domains)
        if free_mail_domains is not None
        else FREE_MAIL_DOMAINS
    )
    stats = ScanStats()
    book: Dict[str, AddressEvidence] = {}

    scan_messages(mail.iter_headers(), own, book, stats)
    if calendar is not None:
        scan_events(calendar.iter_events(), own, book, stats)
    stats.addresses_seen = len(book)

    rejections: Counter = Counter()
    survivors = []
    for ev in book.values():
        reason = rejection_reason(ev, own_domains, free_mail)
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
