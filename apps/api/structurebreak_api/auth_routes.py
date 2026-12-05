from __future__ import annotations

import uuid

import pyotp
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import create_access_token, get_current_user, hash_password, verify_password
from .config import get_settings
from .db import get_session
from .models import Tenant, User

router = APIRouter(prefix="/api/v1/auth")
settings = get_settings()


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
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    email = request.email.strip().lower()
    user = await session.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=401, detail="invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="user is inactive")
    if user.totp_secret:
        if not request.totp_code:
            raise HTTPException(status_code=401, detail="totp_required")
        if not pyotp.TOTP(user.totp_secret).verify(request.totp_code, valid_window=1):
            raise HTTPException(status_code=401, detail="invalid totp code")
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


@router.get("/me", response_model=UserOut)
async def me(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    return await _user_out(session, user)
