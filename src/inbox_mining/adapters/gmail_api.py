"""Gmail API adapter: users.messages.list + users.messages.get with format=metadata.

Implements ``inbox_mining.sources.MailSource``. Only the allow-listed headers
are requested, so no body, snippet or attachment is ever transferred.
Production pages the mailbox in 3-month date windows, paces list calls, retries
quota errors with backoff, and records any window it could not read.
"""

from __future__ import annotations

from datetime import datetime
from typing import Iterator, Optional

from ..models import ALLOWED_HEADERS, MessageHeader
from ._http import Fetch, build_url, urllib_fetch

BASE = "https://gmail.googleapis.com/gmail/v1/users/me/messages"


class GmailApiSource:
    """Yields header-only messages for one mailbox, given an OAuth access token."""

    def __init__(self, access_token: str, query: str = "-in:drafts", page_size: int = 500,
                 fetch: Optional[Fetch] = None) -> None:
        self._auth = {"Authorization": f"Bearer {access_token}"}
        self._query = query
        self._page_size = page_size
        self._fetch = fetch or urllib_fetch

    def iter_headers(self) -> Iterator[MessageHeader]:
        token: Optional[str] = None
        while True:
            url = build_url(BASE, {"q": self._query, "maxResults": self._page_size,
                                   "pageToken": token})
            page = self._fetch("GET", url, self._auth, None)
            for ref in page.get("messages") or []:
                yield to_header(self._fetch("GET", metadata_url(ref["id"]), self._auth, None))
            token = page.get("nextPageToken")
            if not token:
                return


def metadata_url(message_id: str) -> str:
    """users.messages.get URL asking for metadata and only the allow-listed headers."""
    params = [("format", "metadata")] + [("metadataHeaders", h) for h in ALLOWED_HEADERS]
    return build_url(f"{BASE}/{message_id}", params)


def to_header(msg: dict) -> MessageHeader:
    """Map a Gmail API message resource to a MessageHeader, keeping allow-listed headers."""
    headers = {
        h["name"]: h["value"]
        for h in (msg.get("payload") or {}).get("headers") or []
        if h.get("name") in ALLOWED_HEADERS
    }
    when = datetime.utcfromtimestamp(int(msg.get("internalDate", "0")) / 1000)
    return MessageHeader(id=msg["id"], thread_id=msg.get("threadId", msg["id"]), date=when,
                         headers=headers, labels=list(msg.get("labelIds") or []))
