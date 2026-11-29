"""M6 no-show job (rule 15), auto-block (16), and undo-lifts-auto-not-admin (14/17)."""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta

import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.clock import FixedClock
from app.db import Base
from app.models import Offer, Partner, Reservation, Store, User
from app.services import blocks, offers, pickups
from tests.dbutil import create_database, db_url, drop_database

BLOCK_DB = "surplus_blocks_test"
NOW = datetime(2026, 11, 30, 21, 0, tzinfo=UTC)
CLOCK = FixedClock(NOW)
TODAY = date(2026, 11, 30)


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker]:
    await create_database(BLOCK_DB)
    engine = create_async_engine(db_url(BLOCK_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(BLOCK_DB)


async def _store(session: AsyncSession) -> Store:
    partner = Partner(
        name=f"P-{uuid.uuid4().hex[:8]}",
        contact_name="K",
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
    await session.flush()
    return store


async def _offer(
    session: AsyncSession, store: Store, *, day: date, end: datetime, status: str = "active"
) -> Offer:
    offer = Offer(
        store_id=store.id,
        date=day,
        quantity_total=5,
        quantity_reserved=1,
        price=400,
        original_value=1200,
        pickup_start=end - timedelta(hours=2),
        pickup_end=end,
        bag_description="Mix",
        status=status,
    )
    session.add(offer)
    await session.flush()
    return offer


async def _reservation(
    session: AsyncSession, offer: Offer, user: User, *, status: str
) -> Reservation:
    reservation = Reservation(
        offer_id=offer.id,
        user_id=user.id,
        quantity=1,
        pickup_code=uuid.uuid4().hex[:5].upper(),
        status=status,
        price_snapshot=400,
    )
    session.add(reservation)
    await session.flush()
    return reservation


async def _user(session: AsyncSession) -> User:
    user = User(phone=f"+387{uuid.uuid4().int % 10**9:09d}", name="U")
    session.add(user)
    await session.flush()
    return user


async def test_no_show_job_marks_and_closes_idempotently(factory: async_sessionmaker) -> None:
    async with factory() as session:
        store = await _store(session)
        # pickup_end 30 min ago, past the 15-min grace
        offer = await _offer(session, store, day=TODAY, end=NOW - timedelta(minutes=30))
        await _reservation(session, offer, await _user(session), status="reserved")
        await session.commit()

        counts = await offers.run_no_show_job(session, CLOCK)
        assert counts == {"no_shows": 1, "ended": 1}

        again = await offers.run_no_show_job(session, CLOCK)
        assert again == {"no_shows": 0, "ended": 0}

        reservation = await session.scalar(select(Reservation))
        assert reservation.status == "no_show"
        assert (await session.get(Offer, offer.id)).status == "ended"


async def test_two_no_shows_trigger_auto_block(factory: async_sessionmaker) -> None:
    async with factory() as session:
        store = await _store(session)
        user = await _user(session)
        offer_a = await _offer(session, store, day=TODAY - timedelta(days=1), end=NOW)
        offer_b = await _offer(session, store, day=TODAY, end=NOW)
        await _reservation(session, offer_a, user, status="no_show")  # one already
        reserved = await _reservation(session, offer_b, user, status="reserved")
        await session.commit()

        await pickups.mark_no_show(session, reserved, CLOCK)  # second → block
        assert user.blocked_until is not None
        assert user.block_source == "auto"


async def test_undo_lifts_auto_block_but_not_admin(factory: async_sessionmaker) -> None:
    async with factory() as session:
        store = await _store(session)
        user = await _user(session)
        offer_a = await _offer(session, store, day=TODAY - timedelta(days=1), end=NOW)
        offer_b = await _offer(session, store, day=TODAY, end=NOW)
        first = await _reservation(session, offer_a, user, status="no_show")  # noqa: F841
        second = await _reservation(session, offer_b, user, status="reserved")
        await session.commit()

        await pickups.mark_no_show(session, second, CLOCK)
        assert user.block_source == "auto"

        # Undo the second no-show: back under threshold, auto block lifts.
        await pickups.undo(session, second, CLOCK)
        assert user.blocked_until is None
        assert user.block_source is None

        # An admin block is not lifted by undoing a no-show.
        await blocks.admin_block(session, user, CLOCK)
        await pickups.mark_no_show(session, second, CLOCK)  # back to no_show
        await pickups.undo(session, second, CLOCK)
        assert user.blocked_until is not None
        assert user.block_source == "admin"
