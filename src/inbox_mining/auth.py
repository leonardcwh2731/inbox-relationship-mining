"""Google connect flow: read-only scopes, encrypted token storage, operator-started scan.

Two separate events, on purpose:

1. **Connect.** The client grants access in Google's consent screen. The callback
   exchanges the code, refuses any grant that includes a write scope, encrypts
   the refresh token and stores it. Nothing is scanned.
2. **Scan.** An operator explicitly starts the scan for that client. Only then
   is a mailbox read.

Keeping them apart means a client can connect on a sales call without their
inbox being read before anyone has agreed what happens next.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Dict, List, Optional, Protocol
from urllib.parse import urlencode

from cryptography.fernet import Fernet

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"

# Read-only by construction. gmail.metadata would be narrower, but it does not
# allow search queries, which the date-window scan needs.
READ_ONLY_SCOPES = (
    "openid",
    "email",
    "profile",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
)

_WRITE_SCOPE_MARKERS = ("gmail.modify", "gmail.send", "gmail.compose", "mail.google.com/",
                        "auth/calendar.events", "auth/calendar ")


class ScopeError(ValueError):
    """Raised when a grant contains anything beyond the read-only scope set."""


class ScanNotAllowed(RuntimeError):
    """Raised when a scan is requested for a client that is not connected."""


class ConnectionState(str, enum.Enum):
    NOT_CONNECTED = "not_connected"
    CONNECTED_AWAITING_OPERATOR = "connected_awaiting_operator"
    SCANNING = "scanning"
    SCANNED = "scanned"


@dataclass
class TokenGrant:
    """What the OAuth provider returns after a code exchange."""

    account_email: str
    refresh_token: str
    scopes: List[str]


class OAuthProvider(Protocol):
    """Exchanges an authorization code for a token grant."""

    def exchange_code(self, code: str) -> TokenGrant: ...


class TokenCipher(Protocol):
    def encrypt(self, plaintext: str) -> bytes: ...
    def decrypt(self, ciphertext: bytes) -> str: ...


class FernetCipher:
    """Symmetric encryption for stored refresh tokens. The key comes from the environment."""

    def __init__(self, key: bytes) -> None:
        self._f = Fernet(key)

    def encrypt(self, plaintext: str) -> bytes:
        return self._f.encrypt(plaintext.encode())

    def decrypt(self, ciphertext: bytes) -> str:
        return self._f.decrypt(ciphertext).decode()


class TokenStore(Protocol):
    def save(self, account_email: str, ciphertext: bytes, scopes: List[str]) -> None: ...
    def load(self, account_email: str) -> Optional[bytes]: ...


class InMemoryTokenStore:
    """Holds only ciphertext. A real store is a database row with the same shape."""

    def __init__(self) -> None:
        self.rows: Dict[str, Dict[str, object]] = {}

    def save(self, account_email: str, ciphertext: bytes, scopes: List[str]) -> None:
        self.rows[account_email] = {"ciphertext": ciphertext, "scopes": list(scopes)}

    def load(self, account_email: str) -> Optional[bytes]:
        row = self.rows.get(account_email)
        return row["ciphertext"] if row else None  # type: ignore[return-value]


def consent_url(client_id: str, redirect_uri: str, state: str) -> str:
    """Build the Google consent URL. ``access_type=offline`` asks for a refresh token."""
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(READ_ONLY_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def assert_read_only(scopes: List[str]) -> None:
    """Refuse a grant that carries any scope that could write, send or delete."""
    for scope in scopes:
        padded = scope + " "
        if any(marker in padded for marker in _WRITE_SCOPE_MARKERS):
            raise ScopeError(f"write-capable scope refused: {scope}")
        if scope not in READ_ONLY_SCOPES:
            raise ScopeError(f"unexpected scope refused: {scope}")


@dataclass
class ConnectionService:
    """Owns the connect -> operator-approved scan lifecycle for every client."""

    provider: OAuthProvider
    cipher: TokenCipher
    store: TokenStore
    states: Dict[str, ConnectionState] = field(default_factory=dict)
    audit: List[str] = field(default_factory=list)

    def handle_callback(self, code: str) -> str:
        """Handle Google's redirect. Stores the encrypted token. Never starts a scan."""
        grant = self.provider.exchange_code(code)
        assert_read_only(grant.scopes)
        self.store.save(grant.account_email, self.cipher.encrypt(grant.refresh_token),
                        grant.scopes)
        self.states[grant.account_email] = ConnectionState.CONNECTED_AWAITING_OPERATOR
        self.audit.append(f"connected {grant.account_email}")
        return grant.account_email

    def state(self, account_email: str) -> ConnectionState:
        return self.states.get(account_email, ConnectionState.NOT_CONNECTED)

    def start_scan(
        self,
        account_email: str,
        operator: str,
        scan: Callable[[str], object],
        now: Optional[datetime] = None,
    ) -> object:
        """Run ``scan(refresh_token)`` for a connected client, on an operator's explicit request."""
        if not operator:
            raise ScanNotAllowed("a named operator must start the scan")
        if self.state(account_email) != ConnectionState.CONNECTED_AWAITING_OPERATOR:
            raise ScanNotAllowed(f"{account_email} is {self.state(account_email).value}")
        ciphertext = self.store.load(account_email)
        if ciphertext is None:
            raise ScanNotAllowed("no stored token")
        stamp = (now or datetime.utcnow()).isoformat(timespec="seconds")
        self.audit.append(f"{stamp} scan started for {account_email} by {operator}")
        self.states[account_email] = ConnectionState.SCANNING
        result = scan(self.cipher.decrypt(ciphertext))
        self.states[account_email] = ConnectionState.SCANNED
        return result


class MockOAuthProvider:
    """Returns a fixed grant for any code. Used by the demo and tests."""

    def __init__(self, account_email: str, scopes: Optional[List[str]] = None) -> None:
        self.account_email = account_email
        self.scopes = list(scopes) if scopes is not None else list(READ_ONLY_SCOPES)

    def exchange_code(self, code: str) -> TokenGrant:
        return TokenGrant(self.account_email, f"mock-refresh-{code}", self.scopes)
