"""Optional second opinion on addresses the deterministic rules let through.

The rules catch the common junk. A model is good at the long tail: list
aliases, odd automated senders, team mailboxes with unusual names. It only
ever REMOVES addresses from the list, never adds one, and a failed call
removes nothing. In production this is Claude Haiku
(``adapters/claude_haiku.py``); the mock below is the default.
"""

from __future__ import annotations

import os
import re
from typing import Iterable, Protocol, Set

_LIST_ALIAS = re.compile(r"-(list|group|announce|all|everyone)$")


class AddressJudge(Protocol):
    def not_people(self, emails: Iterable[str]) -> Set[str]:
        """Return the subset of ``emails`` that are not a real person's work address."""
        ...


class MockJudge:
    """Deterministic stand-in for the model: flags mailing-list style aliases."""

    def not_people(self, emails: Iterable[str]) -> Set[str]:
        return {e for e in emails if _LIST_ALIAS.search(e.split("@", 1)[0])}


def default_judge() -> AddressJudge:
    """Claude Haiku adapter when ``ANTHROPIC_API_KEY`` is set, else the mock."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            from .adapters.claude_haiku import ClaudeHaikuJudge

            return ClaudeHaikuJudge()
        except Exception:  # noqa: BLE001
            pass
    return MockJudge()
