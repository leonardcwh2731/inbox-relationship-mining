"""Claude Haiku adapter: a second opinion on addresses the rules let through.

Implements ``inbox_mining.judge.AddressJudge``. Needs ``ANTHROPIC_API_KEY`` and
the ``anthropic`` package (``pip install -e .[anthropic]``). It can only flag
addresses for removal, and a failed call flags nothing.
"""

from __future__ import annotations

import json
import os
from typing import Iterable, List, Set

MODEL = "claude-haiku-4-5-20251001"
BATCH_SIZE = 50  # production value

# example prompt, simplified
PROMPT = (
    "Classify each email address. valid=true only for a real person's work address. "
    "valid=false for shared inboxes, automated senders, mailing lists, newsletters, "
    "personal free-mail, or random-looking aliases. Reply with only a JSON array of "
    '{"email": "...", "valid": true|false}.'
)


def last_json_array(text: str) -> list:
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


class ClaudeHaikuJudge:
    """Batches addresses to Claude Haiku and returns the ones it marks invalid."""

    def __init__(self, model: str = MODEL, batch_size: int = BATCH_SIZE) -> None:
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
                    model=self._model, max_tokens=4096, system=PROMPT,
                    messages=[{"role": "user", "content": "\n".join(chunk)}],
                )
                rows = last_json_array(resp.content[0].text)
            except Exception:  # noqa: BLE001 - a failed call must remove nothing
                continue
            known = set(chunk)
            for row in rows:
                if isinstance(row, dict) and row.get("email") in known \
                        and row.get("valid") is False:
                    flagged.add(row["email"])
        return flagged
