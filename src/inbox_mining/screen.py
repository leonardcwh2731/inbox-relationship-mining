"""Decide, per address, whether it holds a real relationship, and if not, why.

Rules run in a fixed order and the first one that fires is the recorded
reason, so the rejection counts in the report add up to the addresses dropped.
"""

from __future__ import annotations

from typing import AbstractSet, Optional, Set

from .filters import FREE_MAIL_DOMAINS, is_automated_address, is_free_mail, is_role_mailbox
from .models import AddressEvidence

# Rejection reasons, in the order they are checked.
INTERNAL = "internal_colleague"
ROLE = "role_mailbox"
AUTOMATED = "automated_sender"
FREE_MAIL = "personal_free_mail"
NEWSLETTER = "newsletter_sender"
DRAFT_ONLY = "drafts_only"
MASS_ONLY = "mass_distribution_only"
NO_RECIPROCITY = "no_reciprocity"
JUDGED = "judged_not_a_person"

REASON_ORDER = (INTERNAL, ROLE, AUTOMATED, FREE_MAIL, NEWSLETTER, DRAFT_ONLY, MASS_ONLY,
                NO_RECIPROCITY, JUDGED)


def is_reciprocal(ev: AddressEvidence) -> bool:
    """Someone actually engaged: the contact wrote, the client wrote TO them, or they met.

    Cc-only appearances and large meetings do not count. Being copied on a
    thread, or invited to a 60-person seminar, is not a relationship.
    """
    return ev.messages_from_contact > 0 or ev.client_wrote_to > 0 or ev.small_meetings > 0


def rejection_reason(
    ev: AddressEvidence,
    client_domains: Set[str],
    free_mail_domains: AbstractSet[str] = FREE_MAIL_DOMAINS,
) -> Optional[str]:
    """Return the first rule that rejects this address, or ``None`` if it qualifies."""
    if ev.domain in client_domains:
        return INTERNAL
    if is_role_mailbox(ev.email):
        return ROLE
    if is_automated_address(ev.email):
        return AUTOMATED
    if is_free_mail(ev.email, free_mail_domains):
        return FREE_MAIL
    if (
        ev.messages_from_contact > 0
        and ev.bulk_messages_from_contact == ev.messages_from_contact
        and ev.client_wrote_to == 0
    ):
        return NEWSLETTER
    real_activity = (ev.messages_from_contact + ev.client_wrote_to + ev.cc_only_appearances
                     + ev.small_meetings)
    if real_activity == 0:
        if ev.blast_appearances == 0 and ev.large_meetings == 0:
            return DRAFT_ONLY
        return MASS_ONLY
    if not is_reciprocal(ev):
        return NO_RECIPROCITY
    return None
