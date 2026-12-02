"""Plain-text report of a mining run."""

from __future__ import annotations

from typing import List

from .models import MiningResult
from .screen import REASON_ORDER

_REASON_LABELS = {
    "internal_colleague": "Internal colleague (client's own domain)",
    "role_mailbox": "Role / shared mailbox (info@, billing@ ...)",
    "automated_sender": "Automated sender (no-reply, notifications ...)",
    "personal_free_mail": "Personal free-mail / ISP domain",
    "newsletter_sender": "Newsletter (bulk headers, never written to)",
    "drafts_only": "Only ever in an unsent draft",
    "mass_distribution_only": "Only on blasts (>20 recipients) or big invites",
    "no_reciprocity": "No reciprocity (Cc-only or one-way)",
    "judged_not_a_person": "Second-opinion check: not a person",
}


def format_report(result: MiningResult, limit: int = 15) -> str:
    """Render the run as a readable text block."""
    s = result.stats
    lines: List[str] = []
    lines.append("SCAN")
    lines.append(f"  messages scanned (headers only) {s.messages_scanned:>6}")
    lines.append(f"  drafts excluded                 {s.drafts_excluded:>6}")
    lines.append(f"  blast messages (>20 recipients) {s.blast_messages:>6}")
    lines.append(f"  calendar events scanned         {s.events_scanned:>6}")
    lines.append(f"  large events (>20 attendees)    {s.large_events:>6}")
    lines.append(f"  unique addresses seen           {s.addresses_seen:>6}")
    lines.append("")
    lines.append("REJECTED, BY RULE (first rule that fired)")
    total = 0
    for reason in REASON_ORDER:
        n = result.rejections.get(reason, 0)
        total += n
        lines.append(f"  {_REASON_LABELS[reason]:<48} {n:>5}")
    kept = s.addresses_seen - total
    lines.append(f"  {'Kept':<48} {kept:>5}")
    lines.append("")
    people = result.relationships
    lines.append(
        f"RELATIONSHIPS: {len(people)} people from {kept} addresses "
        f"({result.merged_addresses} merged by name)"
    )
    header = (f"  {'Name':<20} {'Latest domain':<30} {'Wrote':>5} {'To':>3} {'Mtg':>3}"
              f"  {'First seen':<10}  Last touch")
    lines.append(header)
    for r in people[:limit]:
        domain = r.last_touch_email.rsplit("@", 1)[-1]
        lines.append(
            f"  {r.name[:20]:<20} {domain[:30]:<30} {r.messages_from_contact:>5} "
            f"{r.client_wrote_to:>3} {r.small_meetings:>3}  {r.first_seen:%Y-%m-%d}  "
            f"{r.last_touch:%Y-%m-%d}"
        )
        if r.moved_on:
            lines.append(f"      address moved: {r.first_seen_email} -> {r.last_touch_email}")
    if len(people) > limit:
        lines.append(f"  ... and {len(people) - limit} more")
    return "\n".join(lines)
