"""Address- and message-level screens.

Each function answers one narrow question so the pipeline can count exactly
which rule rejected each address. All lists here are short, generic examples;
a production deployment keeps a longer list in one shared place so every caller
inherits a new entry.
"""

from __future__ import annotations

import re
from typing import AbstractSet, Iterable

from .models import MessageHeader

# A message with MORE than this many To+Cc recipients is mass distribution.
# Real one-to-one and small-team mail sits well under it; campaign blasts and
# all-hands invites sit far over it. # production value
BLAST_RECIPIENT_CAP = 20

# A calendar event with more attendees than this is a seminar, not a meeting.
MEETING_ATTENDEE_CAP = 20  # production value (same cap as messages)

# Consumer mail and ISP domains. An address here names no company, so it can
# never anchor a work relationship. Shortened example list; production keeps a
# longer one in one shared place.
FREE_MAIL_DOMAINS = frozenset(
    {
        "gmail.com",
        "googlemail.com",
        "yahoo.com",
        "hotmail.com",
        "outlook.com",
        "live.com",
        "icloud.com",
        "me.com",
        "aol.com",
        "proton.me",
        "comcast.net",
        "verizon.net",
    }
)

# Shared or system mailboxes. Never a person. Shortened example list.
ROLE_LOCALPARTS = frozenset(
    {
        "info", "admin", "support", "help", "hello", "team", "contact", "sales",
        "billing", "invoices", "accounts", "accounting", "careers", "jobs", "hr",
        "office", "press", "media", "marketing", "events", "orders", "service",
        "enquiries", "inquiries", "security", "privacy", "legal", "finance",
    }
)

# Local parts that mark an automated or newsletter sender. Shortened example list.
AUTOMATED_LOCALPARTS = frozenset(
    {
        "noreply", "no-reply", "donotreply", "do-not-reply", "mailer-daemon",
        "postmaster", "notifications", "notification", "alerts", "newsletter",
        "news", "updates", "digest", "bounce", "bounces", "calendar-notification",
    }
)

_SEPARATORS = (".", "-", "_", "+")
_RANDOM_LOCAL = re.compile(r"^[a-z0-9]{20,}$")


def _matches_word_list(local: str, words: Iterable[str]) -> bool:
    """True when ``local`` is a listed word or a listed word plus a separator suffix."""
    for word in words:
        if local == word:
            return True
        if any(local.startswith(word + sep) for sep in _SEPARATORS):
            return True
    return False


def is_free_mail(email: str, domains: AbstractSet[str] = FREE_MAIL_DOMAINS) -> bool:
    """True for a consumer or ISP domain. Exact domain match, so ``notgmail.com`` is work mail."""
    domain = (email or "").strip().lower().rsplit("@", 1)[-1]
    return bool(domain) and domain in domains


def is_role_mailbox(email: str) -> bool:
    """True for shared inboxes such as ``info@`` or ``billing.us@``."""
    local = (email or "").strip().lower().split("@", 1)[0]
    return not local or _matches_word_list(local, ROLE_LOCALPARTS)


def is_automated_address(email: str) -> bool:
    """True for no-reply, notification and newsletter senders, or random-looking locals."""
    local = (email or "").strip().lower().split("@", 1)[0]
    if _matches_word_list(local, AUTOMATED_LOCALPARTS):
        return True
    # Tracking aliases such as a1b2c3d4e5f6a7b8c9d0@ are never typed by a person.
    return bool(_RANDOM_LOCAL.match(local)) and any(ch.isdigit() for ch in local)


def has_bulk_markers(message: MessageHeader) -> bool:
    """True when headers say the message was sent in bulk (newsletters, list mail, auto-replies)."""
    h = {k.lower(): (v or "").lower() for k, v in message.headers.items()}
    if h.get("list-unsubscribe"):
        return True
    if h.get("precedence") in {"bulk", "list", "junk"}:
        return True
    auto = h.get("auto-submitted", "")
    return bool(auto) and auto != "no"


def is_blast_message(message: MessageHeader, cap: int = BLAST_RECIPIENT_CAP) -> bool:
    """True when this ONE message has more To+Cc recipients than the cap.

    Applied per message, never per thread. A large invite thread often carries
    small replies between the client's own teammates; a per-thread test would
    see those small replies and wave through everyone on the original invite.
    """
    return message.recipient_count > cap
