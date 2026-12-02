"""Mine a professional's real network from Gmail and Calendar headers, read-only."""

from .auth import READ_ONLY_SCOPES, ConnectionService, ConnectionState
from .models import MiningResult, Relationship
from .pipeline import mine_relationships

__all__ = [
    "READ_ONLY_SCOPES",
    "ConnectionService",
    "ConnectionState",
    "MiningResult",
    "Relationship",
    "mine_relationships",
]
