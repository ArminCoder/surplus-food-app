"""M6 pickup/undo: fee snapshot (rule 13) and the midnight undo cutoff (rule 14)."""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.clock import FixedClock
from app.core.errors import AppError
from app.db import Base
from app.models import Offer, Partner, Reservation, Store, User
from app.services import pickups
from tests.dbutil import create_database, db_url, drop_database

PICKUP_DB = "surplus_pickups_test"
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
CLOCK = FixedClock(NOW)
TODAY = date(2026, 11, 30)


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker]:
    await create_database(PICKUP_DB)
    engine = create_async_engine(db_url(PICKUP_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(PICKUP_DB)


async def _setup(
    session: AsyncSession,
    *,
    free_until: date,
    fee_per_bag: int = 100,
    quantity: int = 1,
    code: str = "ABCDE",
) -> tuple[Store, Reservation]:
    partner = Partner(
        name=f"P-{uuid.uuid4().hex[:8]}",
        contact_name="K",
        contact_phone="+38733000000",
        contact_email="c@example.com",
        fee_per_bag=fee_per_bag,
        free_until=free_until,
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
    await session.flush()
    offer = Offer(
        store_id=store.id,
        date=TODAY,
        quantity_total=5,
        quantity_reserved=quantity,
        price=400,
        original_value=1200,
        pickup_start=datetime(2026, 11, 30, 18, 0, tzinfo=UTC),
        pickup_end=datetime(2026, 11, 30, 20, 0, tzinfo=UTC),
        bag_description="Mix",
    )
    user = User(phone=f"+387{uuid.uuid4().int % 10**9:09d}", name="U")
    session.add_all([offer, user])
    await session.flush()
    reservation = Reservation(
        offer_id=offer.id,
        user_id=user.id,
        quantity=quantity,
        pickup_code=code,
        status="reserved",
        price_snapshot=400,
    )
    session.add(reservation)
    await session.commit()
    return store, reservation


async def test_fee_zero_within_free_period(factory: async_sessionmaker) -> None:
    async with factory() as session:
        _, reservation = await _setup(session, free_until=TODAY)  # today <= free_until
        done = await pickups.pickup(session, reservation, CLOCK)
        assert done.status == "picked_up"
        assert done.picked_up_at is not None
        assert done.fee_snapshot == 0


async def test_fee_charged_after_free_period(factory: async_sessionmaker) -> None:
    async with factory() as session:
        _, reservation = await _setup(
            session, free_until=TODAY - timedelta(days=1), fee_per_bag=100, quantity=2
        )
        done = await pickups.pickup(session, reservation, CLOCK)
        assert done.fee_snapshot == 200  # fee_per_bag * quantity


async def test_pickup_by_code(factory: async_sessionmaker) -> None:
    async with factory() as session:
        store, _ = await _setup(session, free_until=TODAY, code="K7M4P")
        done = await pickups.pickup_by_code(session, store, "k7m4p", CLOCK)  # case-insensitive
        assert done.status == "picked_up"
        with pytest.raises(AppError) as exc:
            await pickups.pickup_by_code(session, store, "ZZZZZ", CLOCK)
        assert exc.value.code == "code_not_found"


async def test_undo_pickup_clears_fee(factory: async_sessionmaker) -> None:
    async with factory() as session:
        _, reservation = await _setup(session, free_until=TODAY - timedelta(days=1))
        await pickups.pickup(session, reservation, CLOCK)
        reverted = await pickups.undo(session, reservation, CLOCK)
        assert reverted.status == "reserved"
        assert reverted.picked_up_at is None
        assert reverted.fee_snapshot is None


async def test_undo_after_the_day_is_refused(factory: async_sessionmaker) -> None:
    async with factory() as session:
        _, reservation = await _setup(session, free_until=TODAY)
        await pickups.pickup(session, reservation, CLOCK)
        tomorrow = FixedClock(NOW + timedelta(days=1))
        with pytest.raises(AppError) as exc:
            await pickups.undo(session, reservation, tomorrow)
        assert exc.value.code == "too_late_to_undo"
