"""Who is using the assistant (travels with each run)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class UserContext:
    user_id: str = "demo-user"
    name: str = "Demo User"