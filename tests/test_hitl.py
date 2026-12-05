import pytest
from structurebreak_hitl import ActionType, ApprovalService, ApprovalStatus


def test_create_and_approve() -> None:
    service = ApprovalService()
    request = service.create(
        ActionType.APPROVE_ENTRY,
        "HTF/LTF conflict",
        {"symbol": "BTCUSDT", "side": "long"},
    )
    assert request.status is ApprovalStatus.PENDING
    approved = service.approve(request.id, "owner")
    assert approved.status is ApprovalStatus.APPROVED
    assert approved.approved_by == "owner"


def test_reject_and_double_action() -> None:
    service = ApprovalService()
    request = service.create(ActionType.PAUSE_NEW_ENTRIES, "news blackout")
    rejected = service.reject(request.id, "owner")
    assert rejected.status is ApprovalStatus.REJECTED
    with pytest.raises(ValueError):
        service.approve(request.id, "owner")


def test_expiry() -> None:
    service = ApprovalService(default_ttl_seconds=-1)
    request = service.create(ActionType.CLOSE_POSITION, "risk")
    service.expire_stale()
    assert service.get(request.id).status is ApprovalStatus.EXPIRED
