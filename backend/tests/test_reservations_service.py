"""M5 reserve/cancel rules 4-10, with the concurrency guarantee of rule 8."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.clock import FixedClock
from app.core.errors import AppError
from app.db import Base
from app.models import Offer, Reservation, Store, User
from app.services import reservations
from tests.dbutil import create_database, db_url, drop_database

RES_DB = "surplus_reservations_test"
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
CLOCK = FixedClock(NOW)
TODAY = date(2026, 11, 30)


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker]:
    await create_database(RES_DB)
    engine = create_async_engine(db_url(RES_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(RES_DB)


async def _store(session: AsyncSession) -> Store:
    from app.models import Partner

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
    session: AsyncSession,
    store: Store,
    *,
    total: int = 1,
    reserved: int = 0,
    day: date = TODAY,
    start: datetime | None = None,
    end: datetime | None = None,
) -> Offer:
    offer = Offer(
        store_id=store.id,
        date=day,
        quantity_total=total,
        quantity_reserved=reserved,
        price=400,
        original_value=1200,
        pickup_start=start or datetime(2026, 11, 30, 18, 0, tzinfo=UTC),
        pickup_end=end or datetime(2026, 11, 30, 20, 0, tzinfo=UTC),
        bag_description="Mix",
    )
    session.add(offer)
    await session.flush()
    return offer


async def _user(session: AsyncSession, **over) -> User:
    user = User(phone=f"+387{uuid.uuid4().int % 10**9:09d}", name="U", **over)
    session.add(user)
    await session.flush()
    return user


async def test_concurrent_reservations_give_last_bag_once(factory: async_sessionmaker) -> None:
    async with factory() as session:
        offer = await _offer(session, await _store(session), total=1)
        user_ids = [(await _user(session)).id for _ in range(10)]
        offer_id = offer.id
        await session.commit()

    async def _try(user_id: uuid.UUID) -> bool:
        async with factory() as s:
            user = await s.get(User, user_id)
            try:
                await reservations.reserve(s, user, offer_id, 1, CLOCK)
                return True
            except AppError:
                return False

    results = await asyncio.gather(*[_try(uid) for uid in user_ids])
    assert sum(results) == 1  # exactly one winner

    async with factory() as session:
        offer = await session.get(Offer, offer_id)
        assert offer.quantity_reserved == 1
        count = len(list(await session.scalars(select(Reservation))))
        assert count == 1


async def test_reserve_after_cutoff_is_closed(factory: async_sessionmaker) -> None:
    async with factory() as session:
        # pickup_end only 10 min away; cutoff is 15 min, so it is already closed.
        offer = await _offer(session, await _store(session), end=NOW + timedelta(minutes=10))
        user = await _user(session)
        await session.commit()
        with pytest.raises(AppError) as exc:
            await reservations.reserve(session, user, offer.id, 1, CLOCK)
        assert exc.value.code == "too_late_to_reserve"


async def test_one_open_reservation_per_offer(factory: async_sessionmaker) -> None:
    async with factory() as session:
        offer = await _offer(session, await _store(session), total=5)
        user = await _user(session)
        await session.commit()
        await reservations.reserve(session, user, offer.id, 1, CLOCK)
        with pytest.raises(AppError) as exc:
            await reservations.reserve(session, user, offer.id, 1, CLOCK)
        assert exc.value.code == "already_reserved"


async def test_quantity_must_be_one_or_two(factory: async_sessionmaker) -> None:
    async with factory() as session:
        offer = await _offer(session, await _store(session), total=5)
        user = await _user(session)
        await session.commit()
        for bad in (0, 3):
            with pytest.raises(AppError) as exc:
                await reservations.reserve(session, user, offer.id, bad, CLOCK)
            assert exc.value.code == "invalid_quantity"


async def test_max_two_open_reservations(factory: async_sessionmaker) -> None:
    async with factory() as session:
        store = await _store(session)
        # distinct dates so the (store, date) unique constraint allows three offers
        days = [TODAY, date(2026, 12, 1), date(2026, 12, 2)]
        offers = [await _offer(session, store, day=d) for d in days]
        user = await _user(session)
        await session.commit()

        await reservations.reserve(session, user, offers[0].id, 1, CLOCK)
        await reservations.reserve(session, user, offers[1].id, 1, CLOCK)
        with pytest.raises(AppError) as exc:
            await reservations.reserve(session, user, offers[2].id, 1, CLOCK)
        assert exc.value.code == "too_many_open"


async def test_blocked_user_cannot_reserve(factory: async_sessionmaker) -> None:
    async with factory() as session:
        offer = await _offer(session, await _store(session), total=5)
        user = await _user(session, blocked_until=NOW + timedelta(days=5))
        await session.commit()
        with pytest.raises(AppError) as exc:
            await reservations.reserve(session, user, offer.id, 1, CLOCK)
        assert exc.value.code == "user_blocked"


async def test_capacity_is_enforced(factory: async_sessionmaker) -> None:
    async with factory() as session:
        offer = await _offer(session, await _store(session), total=2)
        a, b = await _user(session), await _user(session)
        await session.commit()
        await reservations.reserve(session, a, offer.id, 2, CLOCK)  # takes both
        with pytest.raises(AppError) as exc:
            await reservations.reserve(session, b, offer.id, 1, CLOCK)
        assert exc.value.code == "bags_gone"


async def test_cancel_restores_count(factory: async_sessionmaker) -> None:
    async with factory() as session:
        offer = await _offer(session, await _store(session), total=5)
        user = await _user(session)
        await session.commit()
        reservation = await reservations.reserve(session, user, offer.id, 2, CLOCK)
        assert (await session.get(Offer, offer.id)).quantity_reserved == 2

        cancelled = await reservations.cancel(session, user, reservation.id, CLOCK)
        assert cancelled.status == "cancelled_by_user"
        assert (await session.get(Offer, offer.id)).quantity_reserved == 0


async def test_cancel_after_cutoff_is_refused(factory: async_sessionmaker) -> None:
    async with factory() as session:
        # pickup starts in 30 min; cancel cutoff is 60 min, so it is already too late.
        offer = await _offer(
            session, await _store(session), total=5, start=NOW + timedelta(minutes=30)
        )
        user = await _user(session)
        await session.commit()
        reservation = await reservations.reserve(session, user, offer.id, 1, CLOCK)
        with pytest.raises(AppError) as exc:
            await reservations.cancel(session, user, reservation.id, CLOCK)
        assert exc.value.code == "cannot_cancel"
