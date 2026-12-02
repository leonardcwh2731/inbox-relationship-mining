"""Data shapes shared by the scanner, filters and pipeline.

Everything here is header-level metadata. There is deliberately no field for a
message body or an event description: the scan never needs one, so the types
make it impossible to store one by accident.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from email.utils import getaddresses, parseaddr
from typing import Dict, List, Optional, Set, Tuple

# Header names the scan is allowed to request. Bulk-mail markers are headers too,
# which is what lets newsletter detection run without reading a body.
ALLOWED_HEADERS: Tuple[str, ...] = (
    "From",
    "To",
    "Cc",
    "Date",
    "Subject",
    "List-Unsubscribe",
    "Precedence",
    "Auto-Submitted",
)


@dataclass(frozen=True)
class Address:
    """One parsed mailbox: lower-cased address plus the raw display name."""

    email: str
    display_name: str = ""

    @property
    def local(self) -> str:
        return self.email.split("@", 1)[0]

    @property
    def domain(self) -> str:
        return self.email.rsplit("@", 1)[-1] if "@" in self.email else ""


def parse_one(raw: str) -> Optional[Address]:
    """Parse a single header value like ``Jane Roe <jane@x.example.com>``."""
    name, addr = parseaddr(raw or "")
    addr = (addr or "").strip().lower()
    if "@" not in addr:
        return None
    return Address(addr, (name or "").strip().strip('"').strip("'"))


def parse_many(raw: str) -> List[Address]:
    """Parse a To/Cc header into a de-duplicated list of addresses."""
    out: List[Address] = []
    seen = set()
    for name, addr in getaddresses([raw or ""]):
        addr = (addr or "").strip().lower()
        if "@" in addr and addr not in seen:
            seen.add(addr)
            out.append(Address(addr, (name or "").strip().strip('"').strip("'")))
    return out


@dataclass
class MessageHeader:
    """Metadata for one Gmail message. No body, no snippet."""

    id: str
    thread_id: str
    date: datetime
    headers: Dict[str, str]
    labels: List[str] = field(default_factory=list)

    @property
    def sender(self) -> Optional[Address]:
        return parse_one(self.headers.get("From", ""))

    @property
    def to(self) -> List[Address]:
        return parse_many(self.headers.get("To", ""))

    @property
    def cc(self) -> List[Address]:
        return parse_many(self.headers.get("Cc", ""))

    @property
    def recipient_count(self) -> int:
        return len(self.to) + len(self.cc)

    @property
    def is_draft(self) -> bool:
        return "DRAFT" in self.labels


@dataclass
class CalendarEvent:
    """Metadata for one calendar event: who was invited and when."""

    id: str
    start: datetime
    attendees: List[Address]
    status: str = "confirmed"

    @property
    def is_cancelled(self) -> bool:
        return self.status.lower() == "cancelled"


@dataclass
class AddressEvidence:
    """Everything the scan learned about one address."""

    email: str
    names_seen: Counter = field(default_factory=Counter)
    messages_from_contact: int = 0
    client_wrote_to: int = 0          # client sent, contact on the real To line
    cc_only_appearances: int = 0      # contact was only ever copied
    blast_appearances: int = 0        # seen only on messages over the recipient cap
    bulk_messages_from_contact: int = 0
    small_meetings: int = 0
    large_meetings: int = 0
    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None
    active_months: Set[str] = field(default_factory=set)

    def touch(self, when: datetime) -> None:
        """Record activity at ``when``: widen first/last seen and mark the month active."""
        self.active_months.add(when.strftime("%Y-%m"))
        if self.first_seen is None or when < self.first_seen:
            self.first_seen = when
        if self.last_seen is None or when > self.last_seen:
            self.last_seen = when

    @property
    def domain(self) -> str:
        return self.email.rsplit("@", 1)[-1]


@dataclass
class Relationship:
    """One real person in the client's network, possibly across several addresses."""

    name: str
    addresses: List[str]
    first_seen_email: str
    last_touch_email: str
    first_seen: datetime
    last_touch: datetime
    messages_from_contact: int
    client_wrote_to: int
    small_meetings: int

    @property
    def two_way(self) -> bool:
        return self.messages_from_contact > 0 and self.client_wrote_to > 0

    @property
    def moved_on(self) -> bool:
        """True when the newest address is not the one the relationship started on."""
        return self.first_seen_email != self.last_touch_email


@dataclass
class ScanStats:
    """Volume counters for one run."""

    messages_scanned: int = 0
    drafts_excluded: int = 0
    blast_messages: int = 0
    events_scanned: int = 0
    events_cancelled: int = 0
    large_events: int = 0
    addresses_seen: int = 0


@dataclass
class MiningResult:
    """The output: clean relationships plus how many addresses each rule rejected."""

    relationships: List[Relationship]
    rejections: Counter
    stats: ScanStats
    merged_addresses: int = 0
