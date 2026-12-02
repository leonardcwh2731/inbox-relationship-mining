"""Connecting Google never starts a scan; scopes are read-only; tokens are encrypted."""

from __future__ import annotations

import pytest
from cryptography.fernet import Fernet

from inbox_mining.auth import (
    READ_ONLY_SCOPES,
    ConnectionService,
    ConnectionState,
    FernetCipher,
    InMemoryTokenStore,
    MockOAuthProvider,
    ScanNotAllowed,
    ScopeError,
    consent_url,
)

EMAIL = "client@studio.example.com"


def service(scopes=None):
    return ConnectionService(MockOAuthProvider(EMAIL, scopes), FernetCipher(Fernet.generate_key()),
                             InMemoryTokenStore())


def test_connect_stores_ciphertext_and_does_not_scan():
    svc = service()
    svc.handle_callback("abc")
    row = svc.store.rows[EMAIL]
    assert b"mock-refresh-abc" not in row["ciphertext"]
    assert svc.state(EMAIL) == ConnectionState.CONNECTED_AWAITING_OPERATOR
    assert svc.audit == [f"connected {EMAIL}"]  # no "scan started" line


def test_scan_requires_a_named_operator_and_a_connection():
    svc = service()
    with pytest.raises(ScanNotAllowed):
        svc.start_scan(EMAIL, operator="ops@example.com", scan=lambda token: None)
    svc.handle_callback("abc")
    with pytest.raises(ScanNotAllowed):
        svc.start_scan(EMAIL, operator="", scan=lambda token: None)


def test_operator_scan_receives_the_decrypted_token_and_is_audited():
    svc = service()
    svc.handle_callback("abc")
    seen = []
    svc.start_scan(EMAIL, operator="ops@example.com", scan=seen.append)
    assert seen == ["mock-refresh-abc"]
    assert svc.state(EMAIL) == ConnectionState.SCANNED
    assert "by ops@example.com" in svc.audit[-1]


@pytest.mark.parametrize("extra", [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://mail.google.com/",
    "https://www.googleapis.com/auth/calendar",
])
def test_write_capable_grants_are_refused_and_nothing_is_stored(extra):
    svc = service(list(READ_ONLY_SCOPES) + [extra])
    with pytest.raises(ScopeError):
        svc.handle_callback("abc")
    assert svc.store.rows == {}
    assert svc.state(EMAIL) == ConnectionState.NOT_CONNECTED


def test_consent_url_asks_only_for_read_only_scopes():
    url = consent_url("cid", "https://app.example.com/cb", state="s1")
    assert "gmail.readonly" in url and "calendar.readonly" in url
    assert "gmail.send" not in url and "gmail.modify" not in url
    assert "access_type=offline" in url
