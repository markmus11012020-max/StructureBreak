from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from .models import ActionType, ApprovalRequest, ApprovalStatus


class ApprovalService:
    """In-memory HITL approval workflow.

    The production implementation persists approvals in PostgreSQL and emits an
    audit event. This service keeps the same contract so the API and bots can be
    developed against it. It never executes the action itself.
    """

    def __init__(
        self,
        *,
        default_ttl_seconds: int = 300,
        audit: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> None:
        self.default_ttl_seconds = default_ttl_seconds
        self.audit = audit
        self._items: dict[str, ApprovalRequest] = {}

    def create(
        self,
        action: ActionType,
        reason: str,
        payload: dict[str, Any] | None = None,
        *,
        requested_by: str = "ai",
        ttl_seconds: int | None = None,
    ) -> ApprovalRequest:
        ttl = ttl_seconds or self.default_ttl_seconds
        request = ApprovalRequest(
            id=str(uuid.uuid4()),
            action=action,
            reason=reason,
            payload=payload or {},
            requested_by=requested_by,
            expires_at=datetime.now(UTC) + timedelta(seconds=ttl),
        )
        self._items[request.id] = request
        self._audit("approval.created", request)
        return request

    def list(self, status: ApprovalStatus | None = ApprovalStatus.PENDING) -> list[ApprovalRequest]:
        self.expire_stale()
        items = list(self._items.values())
        if status is not None:
            items = [item for item in items if item.status is status]
        return sorted(items, key=lambda item: item.created_at, reverse=True)

    def get(self, approval_id: str) -> ApprovalRequest | None:
        self.expire_stale()
        return self._items.get(approval_id)

    def approve(self, approval_id: str, actor: str) -> ApprovalRequest:
        request = self._require_pending(approval_id)
        request.status = ApprovalStatus.APPROVED
        request.approved_by = actor
        self._audit("approval.approved", request)
        return request

    def reject(self, approval_id: str, actor: str) -> ApprovalRequest:
        request = self._require_pending(approval_id)
        request.status = ApprovalStatus.REJECTED
        request.approved_by = actor
        self._audit("approval.rejected", request)
        return request

    def mark_executed(self, approval_id: str, result: dict[str, Any]) -> ApprovalRequest:
        request = self._items[approval_id]
        if request.status is not ApprovalStatus.APPROVED:
            raise ValueError("only approved requests can be executed")
        request.status = ApprovalStatus.EXECUTED
        request.result = result
        self._audit("approval.executed", request)
        return request

    def expire_stale(self) -> None:
        now = datetime.now(UTC)
        for request in self._items.values():
            if (
                request.status is ApprovalStatus.PENDING
                and request.expires_at is not None
                and request.expires_at <= now
            ):
                request.status = ApprovalStatus.EXPIRED
                self._audit("approval.expired", request)

    def _require_pending(self, approval_id: str) -> ApprovalRequest:
        self.expire_stale()
        request = self._items.get(approval_id)
        if request is None:
            raise KeyError(approval_id)
        if request.status is not ApprovalStatus.PENDING:
            raise ValueError(f"approval is {request.status.value}")
        return request

    def _audit(self, event: str, request: ApprovalRequest) -> None:
        if self.audit:
            self.audit(event, request.__dict__)
