"""M5 user API: OTP login end-to-end, browse offers, reserve, list, cancel."""

import re
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.api.v1.user as user_api
import app.models  # noqa: F401
from app.core.clock import RealClock
from app.db import Base, get_session
from app.main import app
from app.models import Offer, Partner, Reservation, Store, User
from app.services import offers as offers_service
from tests.dbutil import create_database, db_url, drop_database

USER_API_DB = "surplus_user_api_test"


class RecordingSms:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, message: str) -> None:
        self.sent.append((to, message))


@pytest_asyncio.fixture
async def api_db() -> AsyncIterator[async_sessionmaker]:
    await create_database(USER_API_DB)
    engine = create_async_engine(db_url(USER_API_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(USER_API_DB)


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


async def _seed_offer(
    factory: async_sessionmaker, *, total: int = 3
) -> tuple[uuid.UUID, uuid.UUID]:
    """Active offer for today in the reserve window, plus a user. Returns (offer_id, user_id)."""
    today = offers_service._local_date(RealClock())
    now = datetime.now(UTC)
    async with factory() as session:
        partner = Partner(
            name="Pekara",
            contact_name="K",
            contact_phone="+38733000000",
            contact_email="c@example.com",
            free_until=today,
        )
        session.add(partner)
        await session.flush()
        store = Store(
            partner_id=partner.id,
            name="Objekat",
            address="Ferhadija 1",
            municipality="Centar",
            lat=43.8594,
            lng=18.4256,
            category="bakery",
        )
        session.add(store)
        await session.flush()
        offer = Offer(
            store_id=store.id,
            date=today,
            quantity_total=total,
            quantity_reserved=0,
            price=400,
            original_value=1200,
            pickup_start=now + timedelta(hours=3),
            pickup_end=now + timedelta(hours=5),
            bag_description="Mix peciva",
        )
        user = User(phone="+38761234567", name="Amar")
        session.add_all([offer, user])
        await session.flush()
        await session.commit()
        return offer.id, user.id


async def _login_otp(client: AsyncClient, monkeypatch, phone: str) -> None:
    """Log in through the real OTP flow so the server sets the auth cookie."""
    sms = RecordingSms()
    monkeypatch.setattr(user_api, "get_sms_provider", lambda: sms)
    await client.post("/api/v1/auth/otp/request", json={"phone": phone})
    code = re.search(r"\d{6}", sms.sent[-1][1]).group()
    resp = await client.post("/api/v1/auth/otp/verify", json={"phone": phone, "code": code})
    assert resp.status_code == 200, resp.text


async def test_otp_login_then_me(
    client: AsyncClient, api_db: async_sessionmaker, monkeypatch
) -> None:
    sms = RecordingSms()
    monkeypatch.setattr(user_api, "get_sms_provider", lambda: sms)

    assert (
        await client.post("/api/v1/auth/otp/request", json={"phone": "+38761000222"})
    ).status_code == 200
    code = re.search(r"\d{6}", sms.sent[-1][1]).group()

    resp = await client.post(
        "/api/v1/auth/otp/verify", json={"phone": "+38761000222", "code": code}
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["phone"] == "+38761000222"

    me = await client.get("/api/v1/me")
    assert me.status_code == 200
    assert me.json()["phone"] == "+38761000222"


async def test_offers_are_public(client: AsyncClient, api_db: async_sessionmaker) -> None:
    await _seed_offer(api_db)
    resp = await client.get("/api/v1/offers")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["bags_left"] == 3


async def test_reserve_requires_auth(client: AsyncClient, api_db: async_sessionmaker) -> None:
    offer_id, _ = await _seed_offer(api_db)
    resp = await client.post(f"/api/v1/offers/{offer_id}/reservations", json={"quantity": 1})
    assert resp.status_code == 401


async def test_reserve_list_and_cancel(
    client: AsyncClient, api_db: async_sessionmaker, monkeypatch
) -> None:
    offer_id, _ = await _seed_offer(api_db)
    await _login_otp(client, monkeypatch, "+38761234567")  # the seeded user's phone

    resp = await client.post(f"/api/v1/offers/{offer_id}/reservations", json={"quantity": 2})
    assert resp.status_code == 201, resp.text
    reservation = resp.json()
    assert len(reservation["pickup_code"]) == 5
    assert reservation["can_cancel"] is True
    reservation_id = reservation["id"]

    mine = await client.get("/api/v1/reservations")
    assert mine.status_code == 200
    assert len(mine.json()) == 1

    # Offer now shows one fewer bag available (2 of 3 taken).
    offers_now = (await client.get("/api/v1/offers")).json()
    assert offers_now[0]["bags_left"] == 1

    cancelled = await client.post(f"/api/v1/reservations/{reservation_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled_by_user"

    # Bags are back.
    offers_after = (await client.get("/api/v1/offers")).json()
    assert offers_after[0]["bags_left"] == 3


async def test_rate_after_pickup(
    client: AsyncClient, api_db: async_sessionmaker, monkeypatch
) -> None:
    offer_id, _ = await _seed_offer(api_db)
    await _login_otp(client, monkeypatch, "+38761234567")

    resp = await client.post(f"/api/v1/offers/{offer_id}/reservations", json={"quantity": 1})
    reservation_id = resp.json()["id"]

    # Pickup is the partner flow (tested elsewhere); set it directly here.
    async with api_db() as session:
        reservation = await session.get(Reservation, uuid.UUID(reservation_id))
        reservation.status = "picked_up"
        reservation.picked_up_at = datetime.now(UTC)
        await session.commit()

    rated = await client.post(
        f"/api/v1/reservations/{reservation_id}/rating",
        json={"stars": 5, "comment": "Super"},
    )
    assert rated.status_code == 200, rated.text
    assert rated.json()["rating"]["stars"] == 5
    assert rated.json()["can_rate"] is False

    mine = (await client.get("/api/v1/reservations")).json()
    assert mine[0]["rating"]["stars"] == 5


async def test_delete_account_ends_session(
    client: AsyncClient, api_db: async_sessionmaker, monkeypatch
) -> None:
    await _seed_offer(api_db)
    await _login_otp(client, monkeypatch, "+38761234567")

    resp = await client.delete("/api/v1/me")
    assert resp.status_code == 204, resp.text
    # Session is cleared and the account can no longer authenticate (rule 21).
    assert (await client.get("/api/v1/me")).status_code == 401
