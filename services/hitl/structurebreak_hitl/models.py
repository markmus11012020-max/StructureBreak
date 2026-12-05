from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class ActionType(StrEnum):
    APPROVE_ENTRY = "approve_entry"
    PAUSE_NEW_ENTRIES = "pause_new_entries"
    RESUME = "resume"
    CANCEL_ALL = "cancel_all"
    CLOSE_POSITION = "close_position"
    FLATTEN_ALL = "flatten_all"
    CHANGE_RISK = "change_risk"
    CHANGE_PARAMS = "change_params"
    ROTATE_KEYS = "rotate_keys"
    ENABLE_LIVE = "enable_live"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    EXECUTED = "executed"


@dataclass
class ApprovalRequest:
    action: ActionType
    reason: str
    payload: dict[str, Any] = field(default_factory=dict)
    requested_by: str = "ai"
    id: str = ""
    status: ApprovalStatus = ApprovalStatus.PENDING
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    expires_at: datetime | None = None
    approved_by: str | None = None
    result: dict[str, Any] = field(default_factory=dict)
