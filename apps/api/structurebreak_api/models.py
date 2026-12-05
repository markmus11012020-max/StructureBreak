from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class Tenant(TimestampMixin, Base):
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    plan: Mapped[str] = mapped_column(String(32), default="mvp", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="owner", nullable=False)
    totp_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    telegram_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    vk_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class ExchangeAccount(TimestampMixin, Base):
    __tablename__ = "exchange_accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    exchange: Mapped[str] = mapped_column(String(32), default="binance_usdm", nullable=False)
    label: Mapped[str] = mapped_column(String(120), default="main", nullable=False)
    testnet: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    api_key_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    api_secret_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    permissions_ok: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class StrategyInstance(TimestampMixin, Base):
    __tablename__ = "strategy_instances"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("exchange_accounts.id"), index=True)
    name: Mapped[str] = mapped_column(String(120), default="BOS/CHoCH", nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(16), default="1h")
    mode: Mapped[str] = mapped_column(String(32), default="paper")
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    config_hash: Mapped[str] = mapped_column(String(64), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Position(TimestampMixin, Base):
    __tablename__ = "positions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("exchange_accounts.id"), index=True)
    strategy_id: Mapped[str | None] = mapped_column(
        ForeignKey("strategy_instances.id"), nullable=True
    )
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8))
    qty: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    entry_price: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    mark_price: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    liquidation_price: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    leverage: Mapped[int] = mapped_column(Integer, default=10)
    margin_mode: Mapped[str] = mapped_column(String(16), default="isolated")
    unrealized_pnl: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    unrealized_pnl_pct: Mapped[float] = mapped_column(Numeric(18, 8), default=0)
    funding: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    status: Mapped[str] = mapped_column(String(16), default="open")
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Order(TimestampMixin, Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("exchange_accounts.id"), index=True)
    strategy_id: Mapped[str | None] = mapped_column(
        ForeignKey("strategy_instances.id"), nullable=True
    )
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8))
    order_type: Mapped[str] = mapped_column(String(32))
    qty: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    price: Mapped[float | None] = mapped_column(Numeric(38, 18), nullable=True)
    stop_price: Mapped[float | None] = mapped_column(Numeric(38, 18), nullable=True)
    reduce_only: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(32), default="new")
    client_order_id: Mapped[str] = mapped_column(String(64), unique=True)
    exchange_order_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    filled_qty: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    avg_price: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    raw_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class Trade(TimestampMixin, Base):
    __tablename__ = "trades"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    position_id: Mapped[str | None] = mapped_column(ForeignKey("positions.id"), nullable=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8))
    entry_price: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    exit_price: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    qty: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    pnl: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    pnl_pct: Mapped[float] = mapped_column(Numeric(18, 8), default=0)
    fees: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    funding: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    r_multiple: Mapped[float] = mapped_column(Numeric(18, 8), default=0)
    reason: Mapped[str] = mapped_column(String(120), default="")
    signal_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class ZoneSnapshot(TimestampMixin, Base):
    __tablename__ = "zones"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(16), index=True)
    kind: Mapped[str] = mapped_column(String(32), default="consolidation")
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    low: Mapped[float] = mapped_column(Numeric(38, 18))
    high: Mapped[float] = mapped_column(Numeric(38, 18))
    touches: Mapped[int] = mapped_column(Integer, default=0)
    volume: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    profile_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class Event(TimestampMixin, Base):
    __tablename__ = "events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), default="info")
    category: Mapped[str] = mapped_column(String(32), default="system")
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)


class Approval(TimestampMixin, Base):
    __tablename__ = "approvals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    action: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="pending")
    requested_by: Mapped[str] = mapped_column(String(32), default="ai")
    approved_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    result: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class PaperAccount(TimestampMixin, Base):
    __tablename__ = "paper_accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), unique=True, index=True)
    initial_equity: Mapped[float] = mapped_column(Numeric(38, 18), default=10_000)
    risk_pct: Mapped[float] = mapped_column(Numeric(8, 4), default=2.0)
    leverage: Mapped[int] = mapped_column(Integer, default=10)
    rr: Mapped[float] = mapped_column(Numeric(8, 4), default=2.0)
    timeframe: Mapped[str] = mapped_column(String(16), default="1h")
    is_running: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    halted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    halt_reason: Mapped[str] = mapped_column(String(255), default="")
    peak_equity: Mapped[float] = mapped_column(Numeric(38, 18), default=10_000)
    last_cycle_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class PaperPosition(TimestampMixin, Base):
    __tablename__ = "paper_positions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("paper_accounts.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8))
    qty: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    entry_price: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    stop_price: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    take_profit: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    mark_price: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    liquidation_price: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    leverage: Mapped[int] = mapped_column(Integer, default=10)
    margin: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    unrealized_pnl: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    unrealized_pnl_pct: Mapped[float] = mapped_column(Numeric(18, 8), default=0)
    status: Mapped[str] = mapped_column(String(16), default="open", index=True)
    reason: Mapped[str] = mapped_column(String(120), default="")
    signal_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PaperTrade(TimestampMixin, Base):
    __tablename__ = "paper_trades"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("paper_accounts.id"), index=True)
    position_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8))
    entry_price: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    exit_price: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    qty: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    pnl: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    pnl_pct: Mapped[float] = mapped_column(Numeric(18, 8), default=0)
    fees: Mapped[float] = mapped_column(Numeric(38, 18), default=0)
    r_multiple: Mapped[float] = mapped_column(Numeric(18, 8), default=0)
    reason: Mapped[str] = mapped_column(String(120), default="")
    signal_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PaperApproval(TimestampMixin, Base):
    __tablename__ = "paper_approvals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("paper_accounts.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(16), default="1h")
    side: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    confidence: Mapped[float] = mapped_column(Numeric(8, 4), default=0)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    reasons_json: Mapped[list[Any]] = mapped_column(JSON, default=list)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class NotificationOutbox(TimestampMixin, Base):
    __tablename__ = "notification_outbox"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str | None] = mapped_column(ForeignKey("tenants.id"), nullable=True, index=True)
    event: Mapped[str] = mapped_column(String(64), default="trade")
    title: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    severity: Mapped[str] = mapped_column(String(16), default="info")
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ExecutionSettings(TimestampMixin, Base):
    __tablename__ = "execution_settings"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), primary_key=True)
    mode: Mapped[str] = mapped_column(String(16), default="paper", nullable=False)
    armed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    max_notional_usdt: Mapped[float] = mapped_column(Numeric(18, 2), default=100.0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class BacktestRun(TimestampMixin, Base):
    __tablename__ = "backtest_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="queued")
    config_hash: Mapped[str] = mapped_column(String(64), default="")
    data_hash: Mapped[str] = mapped_column(String(64), default="")
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class DataJob(TimestampMixin, Base):
    __tablename__ = "data_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(16))
    start: Mapped[str] = mapped_column(String(16))
    end: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="queued")
    progress: Mapped[float] = mapped_column(Numeric(5, 2), default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)
    actor: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(120))
    entity: Mapped[str] = mapped_column(String(120), default="")
    before: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    after: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64), default="")
    hash: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
