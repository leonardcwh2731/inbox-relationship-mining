"""Optional second opinion on addresses the deterministic rules let through.

The rules catch the common junk. A model is good at the long tail: list
aliases, odd automated senders, team mailboxes with unusual names. It only
ever REMOVES addresses from the list, never adds one, and a failed call
removes nothing.
"""

from __future__ import annotations

import json
import os
import re
from typing import Iterable, List, Protocol, Set

_LIST_ALIAS = re.compile(r"-(list|group|announce|all|everyone)$")


class AddressJudge(Protocol):
    def not_people(self, emails: Iterable[str]) -> Set[str]:
        """Return the subset of ``emails`` that are not a real person's work address."""
        ...


class MockJudge:
    """Deterministic stand-in for the model: flags mailing-list style aliases."""

    def not_people(self, emails: Iterable[str]) -> Set[str]:
        return {e for e in emails if _LIST_ALIAS.search(e.split("@", 1)[0])}


# example prompt, simplified
_PROMPT = (
    "Classify each email address. valid=true only for a real person's work address. "
    "valid=false for shared inboxes, automated senders, mailing lists, newsletters, "
    "or random-looking aliases. Reply with only a JSON array of "
    '{"email": "...", "valid": true|false}.'
)


def _last_json_array(text: str) -> list:
    """Decode the last complete JSON array in ``text`` (models sometimes revise themselves)."""
    decoder = json.JSONDecoder()
    found: list = []
    i = 0
    while True:
        start = text.find("[", i)
        if start < 0:
            return found
        try:
            value, end = decoder.raw_decode(text, start)
        except ValueError:
            i = start + 1
            continue
        if isinstance(value, list):
            found = value
        i = end


class AnthropicJudge:
    """Real adapter. Needs ``ANTHROPIC_API_KEY`` and the ``anthropic`` package."""

    def __init__(self, model: str = "claude-haiku-4-5", batch_size: int = 50) -> None:
        import anthropic  # imported lazily so the package stays optional

        self._client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        self._model = model
        self._batch = batch_size

    def not_people(self, emails: Iterable[str]) -> Set[str]:
        items: List[str] = list(emails)
        flagged: Set[str] = set()
        for i in range(0, len(items), self._batch):
            chunk = items[i : i + self._batch]
            try:
                resp = self._client.messages.create(
                    model=self._model,
                    max_tokens=4096,
                    system=_PROMPT,
                    messages=[{"role": "user", "content": "\n".join(chunk)}],
                )
                rows = _last_json_array(resp.content[0].text)
            except Exception:  # noqa: BLE001 - a failed call must remove nothing
                continue
            known = set(chunk)
            for row in rows:
                if not isinstance(row, dict) or row.get("email") not in known:
                    continue
                if row.get("valid") is False:
                    flagged.add(row["email"])
        return flagged


def default_judge() -> AddressJudge:
    """Anthropic adapter when a key is set, else the mock."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            return AnthropicJudge()
        except Exception:  # noqa: BLE001
            pass
    return MockJudge()
