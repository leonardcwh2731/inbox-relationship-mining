from __future__ import annotations

from inbox_mining.adapters.claude_haiku import last_json_array as _last_json_array
from inbox_mining.judge import MockJudge
from inbox_mining.sources import message_from_dict


def test_only_allow_listed_headers_survive_parsing():
    raw = {
        "id": "m1", "date": "2024-01-01T10:00:00Z",
        "headers": {"From": "a@x.example.com", "To": "b@x.example.com",
                    "X-Body-Preview": "secret text", "Received": "relay"},
        "body": "full message body",
    }
    m = message_from_dict(raw)
    assert set(m.headers) == {"From", "To"}
    assert not hasattr(m, "body")


def test_mock_judge_flags_list_aliases_only():
    flagged = MockJudge().not_people(["design-list@x.example.com", "jane.roe@x.example.com"])
    assert flagged == {"design-list@x.example.com"}


def test_last_json_array_wins_when_the_model_revises_itself():
    text = '[{"email": "a", "valid": true}] Wait, correction: [{"email": "a", "valid": false}]'
    assert _last_json_array(text) == [{"email": "a", "valid": False}]
    assert _last_json_array("no json here") == []


def test_gmail_adapter_requests_metadata_only_and_pages(monkeypatch):
    from inbox_mining.adapters.gmail_api import GmailApiSource

    calls = []
    pages = {
        None: {"messages": [{"id": "a"}], "nextPageToken": "p2"},
        "p2": {"messages": [{"id": "b"}]},
    }

    def fake_fetch(method, url, headers, body):
        calls.append(url)
        if "/messages/" in url:
            mid = url.split("/messages/")[1].split("?")[0]
            return {"id": mid, "threadId": mid, "internalDate": "1700000000000",
                    "payload": {"headers": [{"name": "From", "value": "a@x.example.com"},
                                            {"name": "Received", "value": "relay"}]}}
        token = "p2" if "pageToken=p2" in url else None
        return pages[token]

    msgs = list(GmailApiSource("tok", fetch=fake_fetch).iter_headers())
    assert [m.id for m in msgs] == ["a", "b"]
    assert msgs[0].headers == {"From": "a@x.example.com"}
    gets = [u for u in calls if "/messages/" in u]
    assert all("format=metadata" in u and "metadataHeaders=From" in u for u in gets)
    assert not any("format=full" in u or "format=raw" in u for u in calls)


def test_calendar_adapter_maps_events(monkeypatch):
    from inbox_mining.adapters.google_calendar import GoogleCalendarSource

    def fake_fetch(method, url, headers, body):
        assert "singleEvents=true" in url
        return {"items": [{"id": "e1", "summary": "dropped", "start": {"date": "2024-03-01"},
                           "attendees": [{"email": "Jane.Roe@acme.example.com"}]}]}

    events = list(GoogleCalendarSource("tok", fetch=fake_fetch).iter_events())
    assert events[0].attendees[0].email == "jane.roe@acme.example.com"


def test_google_oauth_adapter_returns_grant_scopes(monkeypatch):
    from inbox_mining.adapters.google_oauth import GoogleOAuthProvider

    for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REDIRECT_URI"):
        monkeypatch.setenv(k, "test")

    def fake_fetch(method, url, headers, body):
        if method == "POST":
            assert b"grant_type=authorization_code" in body
            return {"access_token": "at", "refresh_token": "rt",
                    "scope": "openid https://www.googleapis.com/auth/gmail.readonly"}
        return {"email": "Client@Studio.example.com"}

    grant = GoogleOAuthProvider(fetch=fake_fetch).exchange_code("c")
    assert grant.account_email == "client@studio.example.com"
    assert grant.refresh_token == "rt"
    assert "https://www.googleapis.com/auth/gmail.readonly" in grant.scopes


def test_sqlite_token_store_round_trip():
    from inbox_mining.adapters.sqlite_store import SQLiteTokenStore

    store = SQLiteTokenStore()
    store.save("c@studio.example.com", b"cipher-1", ["openid"])
    store.save("c@studio.example.com", b"cipher-2", ["openid"])
    assert store.load("c@studio.example.com") == b"cipher-2"
    assert store.load("missing@studio.example.com") is None
