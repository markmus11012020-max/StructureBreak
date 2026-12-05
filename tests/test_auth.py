from collections.abc import AsyncIterator

import pyotp
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from structurebreak_api.db import get_session
from structurebreak_api.main import app
from structurebreak_api.models import Base


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client
    app.dependency_overrides.clear()
    await engine.dispose()


async def test_register_login_and_me(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": "owner@example.com", "password": "secret123", "tenant_name": "Owner"},
    )
    assert response.status_code == 200
    payload = response.json()
    token = payload["access_token"]
    assert payload["user"]["role"] == "owner"

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "secret123"},
    )
    assert login.status_code == 200

    me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "owner@example.com"

    wrong = await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "wrong"},
    )
    assert wrong.status_code == 401


async def test_cookie_session_and_logout(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": "cookie@example.com", "password": "secret123"},
    )
    assert response.status_code == 200
    assert client.cookies.get("sb_access_token")

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "cookie@example.com"

    logout = await client.post("/api/v1/auth/logout")
    assert logout.status_code == 200
    assert not client.cookies.get("sb_access_token")

    after_logout = await client.get("/api/v1/auth/me")
    assert after_logout.status_code == 401


async def test_totp_setup_enable_and_login(client: AsyncClient) -> None:
    register = await client.post(
        "/api/v1/auth/register",
        json={"email": "totp-setup@example.com", "password": "secret123"},
    )
    assert register.status_code == 200

    setup = await client.post("/api/v1/auth/totp/setup")
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    assert "otpauth://" in setup.json()["uri"]

    code = pyotp.TOTP(secret).now()
    enabled = await client.post("/api/v1/auth/totp/enable", json={"code": code})
    assert enabled.status_code == 200

    me = await client.get("/api/v1/auth/me")
    assert me.json()["totp_enabled"] is True

    logout = await client.post("/api/v1/auth/logout")
    assert logout.status_code == 200
    without_code = await client.post(
        "/api/v1/auth/login",
        json={"email": "totp-setup@example.com", "password": "secret123"},
    )
    assert without_code.status_code == 401
    with_code = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "totp-setup@example.com",
            "password": "secret123",
            "totp_code": pyotp.TOTP(secret).now(),
        },
    )
    assert with_code.status_code == 200


async def test_tenant_limit_and_totp(client: AsyncClient) -> None:
    for index in range(3):
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"user{index}@example.com",
                "password": "secret123",
                "tenant_name": f"Tenant {index}",
            },
        )
        assert response.status_code == 200

    fourth = await client.post(
        "/api/v1/auth/register",
        json={"email": "fourth@example.com", "password": "secret123"},
    )
    assert fourth.status_code == 409

    secret = pyotp.random_base32()
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "totp@example.com",
            "password": "secret123",
            "totp_secret": secret,
        },
    )
    assert response.status_code == 409  # tenant limit is checked before user creation


async def test_login_requires_totp_if_configured(client: AsyncClient) -> None:
    secret = pyotp.random_base32()
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "totp2@example.com",
            "password": "secret123",
            "totp_secret": secret,
        },
    )
    assert response.status_code == 200
    missing = await client.post(
        "/api/v1/auth/login",
        json={"email": "totp2@example.com", "password": "secret123"},
    )
    assert missing.status_code == 401
    assert missing.json()["detail"] == "totp_required"
    valid = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "totp2@example.com",
            "password": "secret123",
            "totp_code": pyotp.TOTP(secret).now(),
        },
    )
    assert valid.status_code == 200
