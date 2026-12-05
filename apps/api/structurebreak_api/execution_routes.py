from __future__ import annotations

import pyotp
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import get_current_user
from .db import get_session
from .execution_service import (
    close_live_position,
    execution_state,
    set_execution_mode,
)
from .models import User
from .schemas import ExecutionCloseRequest, ExecutionModeRequest, ExecutionStateOut

router = APIRouter(
    prefix="/api/v1/execution",
    dependencies=[Depends(get_current_user)],
)


@router.get("/state", response_model=ExecutionStateOut)
async def state(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ExecutionStateOut:
    return ExecutionStateOut(**await execution_state(session, user.tenant_id))


@router.post("/mode", response_model=ExecutionStateOut)
async def change_mode(
    request: ExecutionModeRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ExecutionStateOut:
    if request.mode == "live" and user.totp_enabled and user.totp_secret:
        if not request.totp_code:
            raise HTTPException(status_code=400, detail="totp_required")
        if not pyotp.TOTP(user.totp_secret).verify(request.totp_code, valid_window=1):
            raise HTTPException(status_code=400, detail="invalid totp code")
    try:
        result = await set_execution_mode(
            session,
            user.tenant_id,
            request.mode,
            confirm=request.confirm,
            max_notional_usdt=request.max_notional_usdt,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ExecutionStateOut(**result)


@router.post("/close")
async def close_position(
    request: ExecutionCloseRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    ok, message = await close_live_position(session, user.tenant_id, request.symbol)
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    return {"status": "closed", "message": message}
