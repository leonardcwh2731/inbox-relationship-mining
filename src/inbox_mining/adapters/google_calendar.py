"""Google Calendar API adapter: events.list on the primary calendar.

Implements ``inbox_mining.sources.CalendarSource``. Only start time, status and
attendee emails / display names are kept; titles and descriptions are dropped.
"""

from __future__ import annotations

from typing import Iterator, Optional

from ..models import CalendarEvent
from ..sources import event_from_dict
from ._http import Fetch, build_url, urllib_fetch

EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"


class GoogleCalendarSource:
    """Yields events with attendee lists, given an OAuth access token."""

    def __init__(self, access_token: str, time_min: Optional[str] = None,
                 fetch: Optional[Fetch] = None) -> None:
        self._auth = {"Authorization": f"Bearer {access_token}"}
        self._time_min = time_min
        self._fetch = fetch or urllib_fetch

    def iter_events(self) -> Iterator[CalendarEvent]:
        token: Optional[str] = None
        while True:
            url = build_url(EVENTS_URL, {
                "singleEvents": "true", "orderBy": "startTime", "maxResults": 250,
                "timeMin": self._time_min, "pageToken": token,
            })
            page = self._fetch("GET", url, self._auth, None)
            for item in page.get("items") or []:
                start = (item.get("start") or {})
                when = start.get("dateTime") or (start.get("date", "1970-01-01") + "T00:00:00")
                yield event_from_dict({
                    "id": item["id"], "start": when, "status": item.get("status", "confirmed"),
                    "attendees": item.get("attendees") or [],
                })
            token = page.get("nextPageToken")
            if not token:
                return
