"""Display-name cleaning and name matching.

Mail headers usually carry a name next to the address. It is the best free
identity signal we have, but it is noisy: team names, company names, "via"
relays, "Last, First" order, titles and single first names all show up.
``clean_display_name`` keeps only a real full name and returns "" for anything
else, so downstream code can treat "no name" and "not a person" the same way.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Iterable, List

# Words that mark a display name as a team, company or mailbox. Shortened example list.
NOT_A_PERSON_WORDS = frozenset(
    {
        "team", "support", "info", "sales", "admin", "office", "accounts", "billing",
        "payable", "finance", "careers", "marketing", "press", "news", "newsletter",
        "noreply", "notifications", "alerts", "help", "service", "customer", "studio",
        "studios", "agency", "group", "inc", "llc", "ltd", "co", "company", "corp",
        "partners", "hello", "contact", "booking", "calendar", "the", "and", "staff",
        "operations", "desk", "events", "foundation", "association", "productions",
    }
)

TITLES = frozenset(
    {"dr", "mr", "mrs", "ms", "mx", "prof", "phd", "md", "mba", "esq", "cpa", "jr", "sr", "ii",
     "iii"}
)


def _fold(text: str) -> str:
    """Strip accents so 'José' and 'Jose' compare equal."""
    norm = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in norm if not unicodedata.combining(c))


def name_tokens(name: str) -> List[str]:
    """Lower-case letter tokens with titles and credentials removed."""
    out = []
    for tok in re.split(r"[\s\-]+", _fold(name).lower()):
        tok = re.sub(r"[^a-z']", "", tok).strip("'")
        if tok and tok not in TITLES:
            out.append(tok)
    return out


def clean_display_name(raw: str) -> str:
    """Return a person's full name from a header display name, or "" if it is not one.

    Examples:
        ``"Roe, Jane"`` -> ``"Jane Roe"``
        ``"Jane Roe (Acme Studio)"`` -> ``"Jane Roe"``
        ``"Jane Roe via Scheduler"`` -> ``"Jane Roe"``
        ``"Jane"`` -> ``""`` (single word)
        ``"Acme Studio Team"`` -> ``""`` (not a person)
    """
    s = (raw or "").strip().strip('"').strip("'").strip()
    if not s or "@" in s:
        return ""
    s = re.sub(r"\s*[\(\[].*?[\)\]]\s*", " ", s)
    s = re.split(r"\s+(?:via|from|on behalf of)\s+", s, flags=re.I)[0]
    s = re.split(r"\s+[|/]\s+|\s+-\s+", s)[0]
    if "," in s:
        parts = [p.strip() for p in s.split(",") if p.strip()]
        tail = set(name_tokens(parts[1])) if len(parts) > 1 else set()
        if len(parts) == 2 and tail and not (tail <= TITLES):
            s = f"{parts[1]} {parts[0]}"
        else:
            s = parts[0] if parts else ""
    words = [w for w in s.split() if re.sub(r"[^a-z]", "", _fold(w).lower()) not in TITLES]
    s = " ".join(words)
    toks = name_tokens(s)
    if len([t for t in toks if len(t) >= 2]) < 2:
        return ""
    if any(t in NOT_A_PERSON_WORDS for t in toks) or any(ch.isdigit() for ch in s):
        return ""
    if s.islower() or s.isupper():
        s = " ".join(w.capitalize() for w in s.split())
    return s


def pick_display_name(names: Iterable[str]) -> str:
    """The most common clean full name among several seen for one address ("" if none)."""
    counts: Counter = Counter()
    for raw in names:
        cleaned = clean_display_name(raw)
        if cleaned:
            counts[cleaned] += 1
    return counts.most_common(1)[0][0] if counts else ""


def name_key(full_name: str) -> str:
    """Grouping key for dedupe: folded, lower-case, title-free tokens joined by spaces."""
    return " ".join(name_tokens(full_name))


def address_belongs_to(email: str, full_name: str) -> bool:
    """Does the address's local part plausibly belong to this person?

    Accepts a first or last name of 4+ letters inside the local part, the
    initials (``jr``), or first-initial plus surname (``jroe``). This guards the
    name-based merge: a colleague's address that shares a thread with the
    person carries a different name in its local part and is rejected.
    """
    local = (email or "").lower().split("@", 1)[0]
    letters = "".join(ch for ch in local if ch.isalpha())
    toks = name_tokens(full_name)
    if not letters or len(toks) < 2:
        return False
    if any(len(t) >= 4 and t in letters for t in toks):
        return True
    first, last = toks[0], toks[-1]
    initials = "".join(t[0] for t in toks)
    return letters in {initials, first[0] + last, last + first[0]}
