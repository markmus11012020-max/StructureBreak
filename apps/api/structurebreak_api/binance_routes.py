from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from structurebreak_execution import BinanceAPIError, BinanceFuturesClient

from .auth import get_current_user
from .db import get_session
from .models import ExchangeAccount, User
from .secrets import decrypt_secret, encrypt_secret, mask_secret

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


class LivePositionOut(BaseModel):
    symbol: str
    side: str
    qty: float
    entry_price: float
    mark_price: float
    liquidation_price: float
    leverage: int
    margin: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    distance_to_liq_pct: float


class BinanceOverviewOut(BaseModel):
    label: str
    testnet: bool
    total_wallet_balance: float
    available_balance: float
    total_unrealized_pnl: float
    total_margin_balance: float
    positions: list[LivePositionOut] = Field(default_factory=list)
    updated_at: datetime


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
            ExchangeAccount.exchange == "binance_usdm",
            ExchangeAccount.is_active.is_(True),
            ExchangeAccount.testnet.is_(request.testnet),
            ExchangeAccount.label == request.label,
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


@router.get("/binance/overview", response_model=BinanceOverviewOut)
async def binance_overview(
    account_id: str | None = None,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> BinanceOverviewOut:
    if account_id:
        account = await session.scalar(
            select(ExchangeAccount).where(
                ExchangeAccount.id == account_id,
                ExchangeAccount.tenant_id == user.tenant_id,
                ExchangeAccount.is_active.is_(True),
            )
        )
    else:
        account = await session.scalar(
            select(ExchangeAccount)
            .where(
                ExchangeAccount.tenant_id == user.tenant_id,
                ExchangeAccount.is_active.is_(True),
            )
            .order_by(ExchangeAccount.testnet.asc(), ExchangeAccount.created_at.desc())
        )
    if account is None:
        raise HTTPException(status_code=404, detail="Binance account is not connected")
    try:
        api_key = decrypt_secret(account.api_key_encrypted)
        api_secret = decrypt_secret(account.api_secret_encrypted)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    client = BinanceFuturesClient(api_key, api_secret, testnet=account.testnet, timeout=15.0)
    try:
        info = await client.account()
        rows = await client.position_risk()
    except BinanceAPIError as exc:
        raise HTTPException(status_code=400, detail=f"Binance rejected the request: {exc.message}") from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Binance unavailable: {type(exc).__name__}") from exc
    finally:
        await client.close()

    positions: list[LivePositionOut] = []
    for row in rows:
        qty = float(row.get("positionAmt", 0) or 0)
        if qty == 0:
            continue
        entry = float(row.get("entryPrice", 0) or 0)
        mark = float(row.get("markPrice", 0) or 0)
        liq = float(row.get("liquidationPrice", 0) or 0)
        leverage = int(float(row.get("leverage", 0) or 0))
        margin = abs(qty) * entry / leverage if leverage > 0 else 0.0
        pnl = float(row.get("unRealizedProfit", 0) or 0)
        positions.append(
            LivePositionOut(
                symbol=str(row.get("symbol", "")),
                side="long" if qty > 0 else "short",
                qty=abs(qty),
                entry_price=entry,
                mark_price=mark,
                liquidation_price=liq,
                leverage=leverage,
                margin=margin,
                unrealized_pnl=pnl,
                unrealized_pnl_pct=pnl / margin * 100.0 if margin > 0 else 0.0,
                distance_to_liq_pct=abs(mark - liq) / mark * 100.0 if mark > 0 else 0.0,
            )
        )

    return BinanceOverviewOut(
        label=account.label,
        testnet=account.testnet,
        total_wallet_balance=float(info.get("totalWalletBalance", 0) or 0),
        available_balance=float(info.get("availableBalance", 0) or 0),
        total_unrealized_pnl=float(info.get("totalUnrealizedProfit", 0) or 0),
        total_margin_balance=float(info.get("totalMarginBalance", 0) or 0),
        positions=positions,
        updated_at=datetime.now(UTC),
    )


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
