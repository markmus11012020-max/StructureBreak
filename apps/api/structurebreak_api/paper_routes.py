from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import get_current_user
from .config import get_settings
from .db import get_session
from .execution_service import execute_live_approval, get_execution_settings
from .models import Event, NotificationOutbox, User
from .paper_service import (
    close_position_manual,
    decide_approval,
    kill_switch,
    paper_state,
    reset_account,
    set_running,
    update_settings,
)
from .schemas import PaperApprovalOut, PaperResetRequest, PaperSettingsRequest, PaperStateOut

router = APIRouter(prefix="/api/v1/paper", dependencies=[Depends(get_current_user)])
settings = get_settings()


@router.get("/state", response_model=PaperStateOut)
async def state(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperStateOut:
    return PaperStateOut(**await paper_state(session, user.tenant_id))


@router.post("/start", response_model=PaperStateOut)
async def start(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperStateOut:
    return PaperStateOut(**await set_running(session, user.tenant_id, True))


@router.post("/stop", response_model=PaperStateOut)
async def stop(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperStateOut:
    return PaperStateOut(**await set_running(session, user.tenant_id, False))


@router.post("/settings", response_model=PaperStateOut)
async def update_paper_settings(
    request: PaperSettingsRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperStateOut:
    if request.leverage is not None and not 10 <= request.leverage <= 15:
        raise HTTPException(status_code=400, detail="leverage must be between 10 and 15")
    try:
        result = await update_settings(
            session,
            user.tenant_id,
            risk_pct=request.risk_pct,
            leverage=request.leverage,
            rr=request.rr,
            timeframe=request.timeframe,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PaperStateOut(**result)


@router.post("/positions/{position_id}/close")
async def close_position(
    position_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    ok, message = await close_position_manual(session, user.tenant_id, position_id)
    if not ok:
        raise HTTPException(status_code=404, detail=message)
    return {"status": "closed", "message": message}


@router.get("/approvals", response_model=list[PaperApprovalOut])
async def list_approvals(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[PaperApprovalOut]:
    state = await paper_state(session, user.tenant_id)
    return [PaperApprovalOut(**item) for item in state["approvals"]]


@router.post("/approvals/{approval_id}/approve")
async def approve(
    approval_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    handled, live_ok, live_message = await execute_live_approval(
        session, user.tenant_id, approval_id
    )
    if handled:
        if not live_ok:
            raise HTTPException(status_code=400, detail=live_message)
        return {
            "status": live_message,
            "state": await paper_state(session, user.tenant_id),
        }

    ok, message = await decide_approval(session, user.tenant_id, approval_id, True)
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    return {"status": message, "state": await paper_state(session, user.tenant_id)}


@router.post("/approvals/{approval_id}/reject")
async def reject(
    approval_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    ok, message = await decide_approval(session, user.tenant_id, approval_id, False)
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    return {"status": message, "state": await paper_state(session, user.tenant_id)}


@router.post("/kill-switch")
async def paper_kill_switch(
    scope: str = "pause_new_entries",
    confirm: bool = False,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    if scope not in {"pause_new_entries", "cancel_all", "flatten_all"}:
        raise HTTPException(status_code=400, detail="unknown kill switch scope")
    return await kill_switch(session, user.tenant_id, scope, confirm)


@router.post("/reset", response_model=PaperStateOut)
async def reset(
    request: PaperResetRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperStateOut:
    if not request.confirm:
        raise HTTPException(status_code=400, detail="reset requires confirm=true")
    exec_settings = await get_execution_settings(session, user.tenant_id)
    if exec_settings.mode == "live":
        raise HTTPException(
            status_code=400,
            detail="switch to PAPER before resetting the paper account",
        )
    await reset_account(
        session,
        user.tenant_id,
        request.initial_equity if request.initial_equity is not None else 10_000.0,
    )
    return PaperStateOut(**await paper_state(session, user.tenant_id))


@router.get("/events")
async def events(
    limit: int = 40,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    result = await session.execute(
        select(Event)
        .where(Event.tenant_id == user.tenant_id)
        .order_by(Event.created_at.desc())
        .limit(min(max(limit, 1), 200))
    )
    return [
        {
            "id": item.id,
            "severity": item.severity,
            "category": item.category,
            "symbol": item.symbol,
            "title": item.title,
            "summary": item.summary,
            "payload": item.payload,
            "created_at": item.created_at,
        }
        for item in result.scalars()
    ]


@router.post("/notifications/test")
async def test_notification(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    tg_ok = bool(
        settings.telegram_bot_token
        and "CHANGE_ME" not in settings.telegram_bot_token
        and settings.telegram_admin_id
    )
    vk_ok = bool(
        settings.vk_group_token
        and "CHANGE_ME" not in settings.vk_group_token
        and settings.vk_admin_id
    )
    if not (tg_ok or vk_ok):
        raise HTTPException(
            status_code=409,
            detail="Telegram/VK notifications are not configured",
        )
    row = NotificationOutbox(
        id=str(uuid.uuid4()),
        tenant_id=user.tenant_id,
        event="test",
        title="StructureBreak: тест уведомлений",
        body="Проверка Telegram/VK. Paper engine работает, live execution выключен.",
        severity="info",
        status="pending",
    )
    session.add(row)
    await session.commit()
    return {"status": "queued", "id": row.id}
