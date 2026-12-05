from __future__ import annotations

import time
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from structurebreak_execution import BinanceAPIError, BinanceFuturesClient

from .auth import get_current_user
from .db import get_session
from .models import ExchangeAccount, User
from .secrets import encrypt_secret, mask_secret

router = APIRouter(prefix="/api/v1/accounts")


class BinanceCredentials(BaseModel):
    api_key: str = Field(min_length=8, max_length=256)
    api_secret: str = Field(min_length=8, max_length=256)
    testnet: bool = True
    label: str = Field(default="main", max_length=120)


class BinanceTestOut(BaseModel):
    status: str
    latency_ms: int
    can_trade: bool
    can_withdraw: bool | None = None
    message: str


class BinanceAccountOut(BaseModel):
    id: str
    label: str
    testnet: bool
    masked_api_key: str
    permissions_ok: bool
    created_at: datetime


async def _check_binance(api_key: str, api_secret: str, testnet: bool) -> BinanceTestOut:
    client = BinanceFuturesClient(api_key, api_secret, testnet=testnet, timeout=15.0)
    started = time.perf_counter()
    try:
        await client.ping()
        account = await client.account()
    except BinanceAPIError as exc:
        raise HTTPException(status_code=400, detail=f"Binance rejected the key: {exc.message}") from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Binance connection failed: {type(exc).__name__}") from exc
    finally:
        await client.close()

    latency = int((time.perf_counter() - started) * 1000)
    can_trade = bool(account.get("canTrade", False))
    can_withdraw = account.get("canWithdraw")
    if not can_trade:
        raise HTTPException(
            status_code=400,
            detail="API key cannot trade USDⓈ-M futures. Enable Futures trading permission.",
        )
    message = "Connection OK"
    if can_withdraw is True:
        message = "Connection OK, but the account reports withdrawal permission. Use a trade-only key."
    return BinanceTestOut(
        status="ok",
        latency_ms=latency,
        can_trade=can_trade,
        can_withdraw=can_withdraw,
        message=message,
    )


@router.post("/binance/test", response_model=BinanceTestOut)
async def test_binance(
    request: BinanceCredentials,
    user: User = Depends(get_current_user),
) -> BinanceTestOut:
    return await _check_binance(request.api_key, request.api_secret, request.testnet)


@router.post("/binance", response_model=BinanceAccountOut)
async def connect_binance(
    request: BinanceCredentials,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> BinanceAccountOut:
    check = await _check_binance(request.api_key, request.api_secret, request.testnet)
    existing = await session.scalar(
        select(ExchangeAccount).where(
            ExchangeAccount.tenant_id == user.tenant_id,
            ExchangeAccount.is_active.is_(True),
        )
    )
    if existing is None:
        existing = ExchangeAccount(
            id=str(uuid.uuid4()),
            tenant_id=user.tenant_id,
            exchange="binance_usdm",
            label=request.label,
            testnet=request.testnet,
            api_key_encrypted="",
            api_secret_encrypted="",
            permissions_ok=check.can_trade,
            is_active=True,
        )
        session.add(existing)
    existing.label = request.label
    existing.testnet = request.testnet
    existing.api_key_encrypted = encrypt_secret(request.api_key)
    existing.api_secret_encrypted = encrypt_secret(request.api_secret)
    existing.permissions_ok = check.can_trade
    existing.is_active = True
    await session.commit()
    await session.refresh(existing)
    return BinanceAccountOut(
        id=existing.id,
        label=existing.label,
        testnet=existing.testnet,
        masked_api_key=mask_secret(request.api_key),
        permissions_ok=existing.permissions_ok,
        created_at=existing.created_at,
    )


@router.get("/binance", response_model=list[BinanceAccountOut])
async def list_binance(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[BinanceAccountOut]:
    accounts = (
        await session.scalars(
            select(ExchangeAccount)
            .where(
                ExchangeAccount.tenant_id == user.tenant_id,
                ExchangeAccount.is_active.is_(True),
            )
            .order_by(ExchangeAccount.created_at.desc())
        )
    ).all()
    return [
        BinanceAccountOut(
            id=account.id,
            label=account.label,
            testnet=account.testnet,
            masked_api_key="••••••••",
            permissions_ok=account.permissions_ok,
            created_at=account.created_at,
        )
        for account in accounts
    ]


@router.delete("/binance/{account_id}")
async def disconnect_binance(
    account_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    account = await session.scalar(
        select(ExchangeAccount).where(
            ExchangeAccount.id == account_id,
            ExchangeAccount.tenant_id == user.tenant_id,
        )
    )
    if account is None:
        raise HTTPException(status_code=404, detail="account not found")
    account.is_active = False
    account.api_key_encrypted = ""
    account.api_secret_encrypted = ""
    await session.commit()
    return {"status": "disconnected"}
