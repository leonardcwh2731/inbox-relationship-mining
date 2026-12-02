"""Tiny JSON-over-HTTPS helper on the standard library (no extra dependencies)."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

Params = Union[Dict[str, Any], List[Tuple[str, Any]]]
Fetch = Callable[[str, str, Optional[Dict[str, str]], Optional[bytes]], dict]


def build_url(base: str, params: Optional[Params] = None) -> str:
    """Append query parameters, dropping ``None`` values. Lists repeat the key."""
    if not params:
        return base
    items = params.items() if isinstance(params, dict) else params
    pairs = [(k, v) for k, v in items if v is not None]
    return f"{base}?{urllib.parse.urlencode(pairs)}"


def urllib_fetch(method: str, url: str, headers: Optional[Dict[str, str]] = None,
                 body: Optional[bytes] = None) -> dict:
    """Default fetch: one HTTPS request, JSON response."""
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - fixed https hosts
        return json.loads(resp.read().decode() or "{}")
