"""Name-based dedupe: one person, several addresses.

People change jobs, so the same person shows up under an old and a new work
address. The cleaned display name is the strongest free signal that two
addresses belong together, but names collide, so a merge also needs:

1. the address's local part to plausibly belong to that name, and
2. the two addresses not to be busy at different companies at the same time.

A wrong split leaves two rows for one person (visible, fixable). A wrong merge
attaches one person's history to a stranger (invisible). The rules lean towards
splitting.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from typing import Dict, List

from .models import AddressEvidence, Relationship
from .names import address_belongs_to, name_key, pick_display_name

# Two addresses at different domains that were both active over a window longer
# than this look like two different people, not one job change. # example values
MAX_CONCURRENT_OVERLAP = timedelta(days=30)


def guess_name_from_address(email: str) -> str:
    """'jane.roe@x' -> 'Jane Roe'. Used only when no header ever carried a clean name."""
    local = email.split("@", 1)[0]
    parts = [p for p in local.replace("_", ".").replace("-", ".").split(".") if p.isalpha()]
    return " ".join(p.capitalize() for p in parts) if len(parts) >= 2 else email


def _overlap(a: AddressEvidence, b: AddressEvidence) -> timedelta:
    if not (a.first_seen and a.last_seen and b.first_seen and b.last_seen):
        return timedelta(0)
    start = max(a.first_seen, b.first_seen)
    end = min(a.last_seen, b.last_seen)
    return max(end - start, timedelta(0))


def can_merge(a: AddressEvidence, b: AddressEvidence, full_name: str) -> bool:
    """True when two same-name addresses are safe to treat as one person."""
    if not (address_belongs_to(a.email, full_name) and address_belongs_to(b.email, full_name)):
        return False
    if a.domain != b.domain and _overlap(a, b) > MAX_CONCURRENT_OVERLAP:
        return False
    return True


def _to_relationship(name: str, members: List[AddressEvidence]) -> Relationship:
    first = min(members, key=lambda e: e.first_seen)
    last = max(members, key=lambda e: e.last_seen)
    return Relationship(
        name=name,
        addresses=sorted(m.email for m in members),
        first_seen_email=first.email,
        last_touch_email=last.email,
        first_seen=first.first_seen,
        last_touch=last.last_seen,
        messages_from_contact=sum(m.messages_from_contact for m in members),
        client_wrote_to=sum(m.client_wrote_to for m in members),
        small_meetings=sum(m.small_meetings for m in members),
    )


def merge_people(survivors: List[AddressEvidence]) -> tuple[List[Relationship], int]:
    """Group qualifying addresses into people. Returns (relationships, addresses_merged)."""
    named: Dict[str, List[AddressEvidence]] = defaultdict(list)
    display: Dict[str, str] = {}
    unnamed: List[AddressEvidence] = []
    for ev in survivors:
        name = pick_display_name(ev.names_seen.elements())
        if name:
            key = name_key(name)
            named[key].append(ev)
            display.setdefault(key, name)
        else:
            unnamed.append(ev)

    people: List[Relationship] = []
    merged = 0
    for key, group in named.items():
        name = display[key]
        clusters: List[List[AddressEvidence]] = []
        for ev in sorted(group, key=lambda e: e.first_seen):
            home = next((c for c in clusters if all(can_merge(m, ev, name) for m in c)), None)
            if home is None:
                clusters.append([ev])
            else:
                home.append(ev)
                merged += 1
        people.extend(_to_relationship(name, c) for c in clusters)
    people.extend(_to_relationship(guess_name_from_address(ev.email), [ev]) for ev in unnamed)
    people.sort(key=lambda r: r.last_touch, reverse=True)
    return people, merged
