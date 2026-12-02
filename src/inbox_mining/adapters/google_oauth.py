"""Google OAuth 2.0 adapter: exchange an authorization code for a refresh token.

Implements ``inbox_mining.auth.OAuthProvider``. Keys come from the environment:
``GOOGLE_CLIENT_ID``, ``GOOGLE_CLIENT_SECRET``, ``GOOGLE_REDIRECT_URI``.
The scope check itself lives in ``ConnectionService`` so it applies to every provider.
"""

from __future__ import annotations

import os
import urllib.parse
from typing import Optional

from ..auth import TokenGrant
from ._http import Fetch, urllib_fetch

TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"


class GoogleOAuthProvider:
    """Exchanges the ``code`` from Google's redirect, then reads the account email."""

    def __init__(self, fetch: Optional[Fetch] = None) -> None:
        self._client_id = os.environ["GOOGLE_CLIENT_ID"]
        self._client_secret = os.environ["GOOGLE_CLIENT_SECRET"]
        self._redirect_uri = os.environ["GOOGLE_REDIRECT_URI"]
        self._fetch = fetch or urllib_fetch

    def exchange_code(self, code: str) -> TokenGrant:
        body = urllib.parse.urlencode({
            "code": code,
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "redirect_uri": self._redirect_uri,
            "grant_type": "authorization_code",
        }).encode()
        tokens = self._fetch("POST", TOKEN_URL,
                             {"Content-Type": "application/x-www-form-urlencoded"}, body)
        refresh = tokens.get("refresh_token")
        if not refresh:
            # Google only returns a refresh token on first consent (or prompt=consent).
            raise ValueError("no refresh_token in Google's response")
        user = self._fetch("GET", USERINFO_URL,
                           {"Authorization": f"Bearer {tokens['access_token']}"}, None)
        return TokenGrant(
            account_email=(user.get("email") or "").lower(),
            refresh_token=refresh,
            scopes=(tokens.get("scope") or "").split(),
        )


def refresh_access_token(refresh_token: str, fetch: Optional[Fetch] = None) -> str:
    """Trade the stored refresh token for a short-lived access token."""
    body = urllib.parse.urlencode({
        "client_id": os.environ["GOOGLE_CLIENT_ID"],
        "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode()
    resp = (fetch or urllib_fetch)(
        "POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, body)
    return resp["access_token"]
