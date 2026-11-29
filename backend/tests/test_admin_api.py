"""M3 admin API: login + CRUD, audience isolation, and login rate limit."""

from collections.abc import AsyncIterator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.security import AUD_PARTNER, create_token, hash_password
from app.db import Base, get_session
from app.main import app
from app.models import Admin, User
from tests.dbutil import create_database, db_url, drop_database

API_DB = "surplus_api_test"
ADMIN_EMAIL = "admin@test.local"
ADMIN_PASSWORD = "secret12345"


@pytest_asyncio.fixture
async def api_db() -> AsyncIterator[async_sessionmaker]:
    await create_database(API_DB)
    engine = create_async_engine(db_url(API_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(API_DB)


@pytest_asyncio.fixture
async def client(api_db: async_sessionmaker) -> AsyncIterator[AsyncClient]:
    async def _override_get_session():
        async with api_db() as session:
            yield session

    app.dependency_overrides[get_session] = _override_get_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def _make_admin(factory: async_sessionmaker, email: str = ADMIN_EMAIL) -> None:
    async with factory() as session:
        session.add(Admin(email=email, password_hash=hash_password(ADMIN_PASSWORD)))
        await session.commit()


async def _login(client: AsyncClient, email: str = ADMIN_EMAIL, password: str = ADMIN_PASSWORD):
    return await client.post(
        "/api/v1/admin/auth/login", json={"email": email, "password": password}
    )


async def test_admin_can_login_and_manage_partners(
    client: AsyncClient, api_db: async_sessionmaker
) -> None:
    await _make_admin(api_db)

    assert (await _login(client)).status_code == 200

    # Create a partner.
    resp = await client.post(
        "/api/v1/admin/partners",
        json={
            "name": "Pekara Test",
            "contact_name": "Kontakt",
            "contact_phone": "+38733000000",
            "contact_email": "p@example.com",
        },
    )
    assert resp.status_code == 201, resp.text
    partner_id = resp.json()["id"]

    # Create a store with coordinates.
    resp = await client.post(
        "/api/v1/admin/stores",
        json={
            "partner_id": partner_id,
            "name": "Objekat 1",
            "address": "Ferhadija 1",
            "municipality": "Centar",
            "lat": 43.8594,
            "lng": 18.4256,
            "category": "bakery",
        },
    )
    assert resp.status_code == 201, resp.text

    # Create a staff login.
    resp = await client.post(
        "/api/v1/admin/staff",
        json={
            "partner_id": partner_id,
            "email": "staff@example.com",
            "password": "staffpass123",
            "name": "Osoblje",
        },
    )
    assert resp.status_code == 201, resp.text
    assert "password_hash" not in resp.json()

    partners = (await client.get("/api/v1/admin/partners")).json()
    assert len(partners) == 1


async def test_partner_token_cannot_call_admin(client: AsyncClient) -> None:
    partner_token = create_token("11111111-1111-1111-1111-111111111111", AUD_PARTNER, 3600)
    client.cookies.set("access_token", partner_token, domain="test")
    resp = await client.get("/api/v1/admin/partners")
    assert resp.status_code == 401
    assert resp.json()["code"] == "not_authenticated"


async def test_eleventh_failed_login_is_refused(
    client: AsyncClient, api_db: async_sessionmaker
) -> None:
    await _make_admin(api_db)

    for _ in range(10):
        resp = await _login(client, password="wrong-password")
        assert resp.status_code == 401

    resp = await _login(client, password="wrong-password")
    assert resp.status_code == 429
    assert resp.json()["code"] == "too_many_attempts"


async def test_admin_can_block_and_unblock_user(
    client: AsyncClient, api_db: async_sessionmaker
) -> None:
    await _make_admin(api_db)
    await _login(client)

    async with api_db() as session:
        user = User(phone="+38761000999", name="Test")
        session.add(user)
        await session.commit()
        user_id = user.id

    blocked = await client.post(f"/api/v1/admin/users/{user_id}/block", json={"reason": "Test"})
    assert blocked.status_code == 200, blocked.text
    assert blocked.json()["block_source"] == "admin"
    assert blocked.json()["blocked_until"] is not None

    unblocked = await client.post(f"/api/v1/admin/users/{user_id}/unblock")
    assert unblocked.status_code == 200
    assert unblocked.json()["blocked_until"] is None
