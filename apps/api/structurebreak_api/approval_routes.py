from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from structurebreak_hitl import ActionType, ApprovalRequest, ApprovalService, ApprovalStatus

from .auth import get_current_user
from .schemas import ApprovalCreateRequest, ApprovalDecisionRequest, ApprovalOut

router = APIRouter(
    prefix="/api/v1/approvals",
    dependencies=[Depends(get_current_user)],
)
service = ApprovalService()


@router.post("", response_model=ApprovalOut)
async def create_approval(request: ApprovalCreateRequest) -> ApprovalOut:
    try:
        action = ActionType(request.action)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"unknown action: {request.action}") from exc
    approval = service.create(
        action,
        request.reason,
        request.payload,
        requested_by=request.requested_by,
        ttl_seconds=request.ttl_seconds,
    )
    return ApprovalOut.from_request(approval)


@router.get("", response_model=list[ApprovalOut])
async def list_approvals(status: str = "pending") -> list[ApprovalOut]:
    if status == "all":
        items = service.list(status=None)
    else:
        try:
            parsed = ApprovalStatus(status)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"unknown status: {status}") from exc
        items = service.list(status=parsed)
    return [ApprovalOut.from_request(item) for item in items]


@router.post("/{approval_id}/approve", response_model=ApprovalOut)
async def approve(approval_id: str, request: ApprovalDecisionRequest) -> ApprovalOut:
    try:
        approval = service.approve(approval_id, request.actor)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="approval not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return ApprovalOut.from_request(approval)


@router.post("/{approval_id}/reject", response_model=ApprovalOut)
async def reject(approval_id: str, request: ApprovalDecisionRequest) -> ApprovalOut:
    try:
        approval = service.reject(approval_id, request.actor)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="approval not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return ApprovalOut.from_request(approval)


@router.post("/{approval_id}/execute", response_model=ApprovalOut)
async def execute(approval_id: str) -> ApprovalOut:
    approval = service.get(approval_id)
    if approval is None:
        raise HTTPException(status_code=404, detail="approval not found")
    if approval.status is not ApprovalStatus.APPROVED:
        raise HTTPException(status_code=409, detail="approval must be approved first")
    # Demo execution: the execution service will consume this in production.
    service.mark_executed(approval_id, {"demo": True, "executed": True})
    approval = service.get(approval_id)
    assert approval is not None
    return ApprovalOut.from_request(approval)


def _to_out(request: ApprovalRequest) -> ApprovalOut:
    return ApprovalOut.from_request(request)
