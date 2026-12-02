from __future__ import annotations

from inbox_mining.judge import MockJudge, _last_json_array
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
