"""M4 partner API: staff login, per-partner isolation, audience isolation, login limit."""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.security import AUD_ADMIN, create_token, hash_password
from app.db import Base, get_session
from app.main import app
from app.models import Offer, Partner, PartnerStaff, Store
from tests.dbutil import create_database, db_url, drop_database

PARTNER_API_DB = "surplus_partner_api_test"
STAFF_PASSWORD = "staffpass123"


@pytest_asyncio.fixture
async def api_db() -> AsyncIterator[async_sessionmaker]:
    await create_database(PARTNER_API_DB)
    engine = create_async_engine(db_url(PARTNER_API_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(PARTNER_API_DB)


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


async def _make_partner_with_staff(
    factory: async_sessionmaker, *, email: str
) -> tuple[uuid.UUID, uuid.UUID]:
    """Create a partner with one store and one staff login. Returns (store_id, offer_id)."""
    async with factory() as session:
        partner = Partner(
            name=f"P-{uuid.uuid4().hex[:8]}",
            contact_name="Kontakt",
            contact_phone="+38733000000",
            contact_email="c@example.com",
            free_until=date(2026, 1, 1),
        )
        session.add(partner)
        await session.flush()
        store = Store(
            partner_id=partner.id,
            name="Objekat",
            address="Adresa 1",
            municipality="Centar",
            lat=43.85,
            lng=18.42,
            category="bakery",
        )
        session.add(store)
        session.add(
            PartnerStaff(
                partner_id=partner.id,
                email=email,
                password_hash=hash_password(STAFF_PASSWORD),
                name="Osoblje",
            )
        )
        await session.flush()
        now = datetime.now(UTC)
        offer = Offer(
            store_id=store.id,
            date=date(2026, 11, 30),
            quantity_total=5,
            price=400,
            original_value=1200,
            pickup_start=now,
            pickup_end=now + timedelta(hours=2),
            bag_description="Mix",
        )
        session.add(offer)
        await session.flush()
        await session.commit()
        return store.id, offer.id


async def _login(client: AsyncClient, email: str, password: str = STAFF_PASSWORD):
    return await client.post(
        "/api/v1/partner/auth/login", json={"email": email, "password": password}
    )


async def test_staff_login_and_sees_only_own_stores(
    client: AsyncClient, api_db: async_sessionmaker
) -> None:
    await _make_partner_with_staff(api_db, email="a@shop.local")
    await _make_partner_with_staff(api_db, email="b@shop.local")

    assert (await _login(client, "a@shop.local")).status_code == 200

    stores = (await client.get("/api/v1/partner/stores")).json()
    assert len(stores) == 1  # only partner A's store


async def test_staff_cannot_touch_other_partner(
    client: AsyncClient, api_db: async_sessionmaker
) -> None:
    await _make_partner_with_staff(api_db, email="a@shop.local")
    b_store_id, b_offer_id = await _make_partner_with_staff(api_db, email="b@shop.local")

    await _login(client, "a@shop.local")

    # Partner B's store and offer are invisible to A (404, not 403).
    assert (await client.get(f"/api/v1/partner/stores/{b_store_id}/weekly-plan")).status_code == 404
    assert (
        await client.patch(f"/api/v1/partner/offers/{b_offer_id}", json={"quantity": 3})
    ).status_code == 404


async def test_audience_isolation(client: AsyncClient, api_db: async_sessionmaker) -> None:
    # An admin cookie cannot drive partner endpoints.
    admin_token = create_token("11111111-1111-1111-1111-111111111111", AUD_ADMIN, 3600)
    client.cookies.set("access_token", admin_token, domain="test")
    resp = await client.get("/api/v1/partner/stores")
    assert resp.status_code == 401
    assert resp.json()["code"] == "not_authenticated"


async def test_eleventh_failed_staff_login_is_refused(
    client: AsyncClient, api_db: async_sessionmaker
) -> None:
    await _make_partner_with_staff(api_db, email="a@shop.local")

    for _ in range(10):
        assert (await _login(client, "a@shop.local", "wrong")).status_code == 401

    resp = await _login(client, "a@shop.local", "wrong")
    assert resp.status_code == 429
    assert resp.json()["code"] == "too_many_attempts"
