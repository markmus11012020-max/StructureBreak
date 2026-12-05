from __future__ import annotations

import time
import uuid

import pyotp
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import create_access_token, get_current_user, hash_password, verify_password
from .config import get_settings
from .db import get_session
from .models import Tenant, User

router = APIRouter(prefix="/api/v1/auth")
settings = get_settings()

_LOGIN_WINDOW_SECONDS = 600
_LOGIN_MAX_FAILURES = 5
_LOGIN_LOCK_SECONDS = 900
_login_attempts: dict[str, dict[str, float]] = {}


def _login_key(request: Request, email: str) -> str:
    client = request.client.host if request.client else "unknown"
    return f"{client}:{email.strip().lower()}"


def _login_block_remaining(key: str) -> int:
    state = _login_attempts.get(key)
    if not state:
        return 0
    now = time.monotonic()
    if state.get("locked_until", 0) > now:
        return int(state["locked_until"] - now)
    if now - state.get("first", now) > _LOGIN_WINDOW_SECONDS:
        _login_attempts.pop(key, None)
    return 0


def _record_login_failure(key: str) -> None:
    now = time.monotonic()
    state = _login_attempts.get(key)
    if state is None or now - state.get("first", now) > _LOGIN_WINDOW_SECONDS:
        state = {"first": now, "failures": 0, "locked_until": 0}
    state["failures"] += 1
    if state["failures"] >= _LOGIN_MAX_FAILURES:
        state["locked_until"] = now + _LOGIN_LOCK_SECONDS
    _login_attempts[key] = state


def _clear_login_failures(key: str) -> None:
    _login_attempts.pop(key, None)


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    tenant_name: str = Field(default="StructureBreak", min_length=1, max_length=120)
    totp_secret: str | None = None


class LoginRequest(BaseModel):
    email: str
    password: str
    totp_code: str | None = None


class UserOut(BaseModel):
    id: str
    email: str
    role: str
    tenant_id: str
    tenant_name: str
    totp_enabled: bool = False


class TOTPSetupOut(BaseModel):
    secret: str
    uri: str


class TOTPCodeRequest(BaseModel):
    code: str = Field(min_length=6, max_length=8)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key="sb_access_token",
        value=token,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        max_age=settings.jwt_expires_minutes * 60,
        path="/",
    )


async def _user_out(session: AsyncSession, user: User) -> UserOut:
    tenant = await session.get(Tenant, user.tenant_id)
    return UserOut(
        id=user.id,
        email=user.email,
        role=user.role,
        tenant_id=user.tenant_id,
        tenant_name=tenant.name if tenant else "",
        totp_enabled=user.totp_enabled,
    )


@router.post("/register", response_model=TokenResponse)
async def register(
    request: RegisterRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    tenant_count = await session.scalar(select(func.count()).select_from(Tenant))
    # First-run bootstrap is always allowed; after that registration is
    # controlled by ALLOW_PUBLIC_REGISTRATION and MAX_TENANTS.
    if not settings.allow_public_registration and (tenant_count or 0) > 0:
        raise HTTPException(status_code=403, detail="public registration is disabled")
    if (tenant_count or 0) >= settings.max_tenants:
        raise HTTPException(status_code=409, detail="maximum number of tenants reached")
    email = request.email.strip().lower()
    existing = await session.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(status_code=409, detail="email already registered")

    tenant = Tenant(
        id=str(uuid.uuid4()),
        name=request.tenant_name.strip(),
        plan="mvp",
        is_active=True,
    )
    user = User(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        email=email,
        password_hash=hash_password(request.password),
        role="owner",
        totp_secret=request.totp_secret,
        totp_enabled=bool(request.totp_secret),
        is_active=True,
    )
    session.add(tenant)
    session.add(user)
    await session.commit()
    await session.refresh(user)
    token = create_access_token(user)
    _set_auth_cookie(response, token)
    return TokenResponse(
        access_token=token,
        user=await _user_out(session, user),
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    request: LoginRequest,
    response: Response,
    http_request: Request,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    email = request.email.strip().lower()
    limit_key = _login_key(http_request, email)
    remaining = _login_block_remaining(limit_key)
    if remaining > 0:
        raise HTTPException(
            status_code=429,
            detail=f"too many login attempts; retry in {remaining} seconds",
        )

    user = await session.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(request.password, user.password_hash):
        _record_login_failure(limit_key)
        raise HTTPException(status_code=401, detail="invalid email or password")
    if not user.is_active:
        _record_login_failure(limit_key)
        raise HTTPException(status_code=403, detail="user is inactive")
    if user.totp_enabled and user.totp_secret:
        if not request.totp_code:
            _record_login_failure(limit_key)
            raise HTTPException(status_code=401, detail="totp_required")
        if not pyotp.TOTP(user.totp_secret).verify(request.totp_code, valid_window=1):
            _record_login_failure(limit_key)
            raise HTTPException(status_code=401, detail="invalid totp code")

    _clear_login_failures(limit_key)
    token = create_access_token(user)
    _set_auth_cookie(response, token)
    return TokenResponse(
        access_token=token,
        user=await _user_out(session, user),
    )


@router.post("/logout")
async def logout(response: Response) -> dict[str, str]:
    response.delete_cookie("sb_access_token", path="/")
    return {"status": "ok"}


@router.post("/totp/setup", response_model=TOTPSetupOut)
async def totp_setup(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> TOTPSetupOut:
    secret = pyotp.random_base32()
    user.totp_secret = secret
    user.totp_enabled = False
    await session.commit()
    return TOTPSetupOut(
        secret=secret,
        uri=pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="StructureBreak"),
    )


@router.post("/totp/enable")
async def totp_enable(
    request: TOTPCodeRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    if not user.totp_secret:
        raise HTTPException(status_code=400, detail="run /totp/setup first")
    if not pyotp.TOTP(user.totp_secret).verify(request.code, valid_window=1):
        raise HTTPException(status_code=400, detail="invalid totp code")
    user.totp_enabled = True
    await session.commit()
    return {"status": "enabled"}


@router.post("/totp/disable")
async def totp_disable(
    request: TOTPCodeRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    if not user.totp_enabled or not user.totp_secret:
        raise HTTPException(status_code=409, detail="totp is not enabled")
    if not pyotp.TOTP(user.totp_secret).verify(request.code, valid_window=1):
        raise HTTPException(status_code=400, detail="invalid totp code")
    user.totp_enabled = False
    user.totp_secret = None
    await session.commit()
    return {"status": "disabled"}


@router.get("/me", response_model=UserOut)
async def me(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    return await _user_out(session, user)
