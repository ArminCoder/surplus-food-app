"""M8 ratings (BRIEF rule 20): only a picked_up reservation, once, within the window."""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.clock import FixedClock
from app.core.config import settings
from app.core.errors import AppError
from app.db import Base
from app.models import Offer, Partner, Reservation, Store, User
from app.services import ratings
from tests.dbutil import create_database, db_url, drop_database

RATINGS_DB = "surplus_ratings_test"
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
CLOCK = FixedClock(NOW)
TODAY = date(2026, 11, 30)


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker]:
    await create_database(RATINGS_DB)
    engine = create_async_engine(db_url(RATINGS_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(RATINGS_DB)


async def _reservation(
    session: AsyncSession,
    *,
    status: str = "picked_up",
    picked_up_at: datetime | None = NOW,
) -> tuple[User, Reservation]:
    partner = Partner(
        name=f"P-{uuid.uuid4().hex[:8]}",
        contact_name="K",
        contact_phone="+38733000000",
        contact_email="c@example.com",
        free_until=TODAY,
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
        quantity_reserved=1,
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
        quantity=1,
        pickup_code="ABCDE",
        status=status,
        price_snapshot=400,
        picked_up_at=picked_up_at,
    )
    session.add(reservation)
    await session.commit()
    return user, reservation


async def test_rate_picked_up_reservation(factory: async_sessionmaker) -> None:
    async with factory() as session:
        user, reservation = await _reservation(session)
        rating = await ratings.rate(session, user, reservation.id, 5, "  Odlično  ", CLOCK)
        assert rating.stars == 5
        assert rating.comment == "Odlično"  # trimmed


async def test_blank_comment_stored_as_null(factory: async_sessionmaker) -> None:
    async with factory() as session:
        user, reservation = await _reservation(session)
        rating = await ratings.rate(session, user, reservation.id, 4, "   ", CLOCK)
        assert rating.comment is None


async def test_cannot_rate_someone_elses_reservation(factory: async_sessionmaker) -> None:
    async with factory() as session:
        _, reservation = await _reservation(session)
        other = User(phone="+38761234567", name="Other")
        session.add(other)
        await session.commit()
        with pytest.raises(AppError) as exc:
            await ratings.rate(session, other, reservation.id, 5, None, CLOCK)
        assert exc.value.code == "reservation_not_found"


@pytest.mark.parametrize("status", ["reserved", "no_show", "cancelled_by_user"])
async def test_cannot_rate_non_picked_up(factory: async_sessionmaker, status: str) -> None:
    async with factory() as session:
        picked = None if status != "picked_up" else NOW
        user, reservation = await _reservation(session, status=status, picked_up_at=picked)
        with pytest.raises(AppError) as exc:
            await ratings.rate(session, user, reservation.id, 5, None, CLOCK)
        assert exc.value.code == "not_picked_up"


async def test_cannot_rate_twice(factory: async_sessionmaker) -> None:
    async with factory() as session:
        user, reservation = await _reservation(session)
        await ratings.rate(session, user, reservation.id, 5, None, CLOCK)
        with pytest.raises(AppError) as exc:
            await ratings.rate(session, user, reservation.id, 3, None, CLOCK)
        assert exc.value.code == "already_rated"


async def test_cannot_rate_after_window(factory: async_sessionmaker) -> None:
    async with factory() as session:
        user, reservation = await _reservation(session)
        late = FixedClock(NOW + timedelta(days=settings.RATING_WINDOW_DAYS, seconds=1))
        with pytest.raises(AppError) as exc:
            await ratings.rate(session, user, reservation.id, 5, None, late)
        assert exc.value.code == "rating_too_late"


@pytest.mark.parametrize("stars", [0, 6, -1])
async def test_invalid_stars(factory: async_sessionmaker, stars: int) -> None:
    async with factory() as session:
        user, reservation = await _reservation(session)
        with pytest.raises(AppError) as exc:
            await ratings.rate(session, user, reservation.id, stars, None, CLOCK)
        assert exc.value.code == "invalid_stars"


async def test_can_rate_helper_and_map(factory: async_sessionmaker) -> None:
    async with factory() as session:
        user, reservation = await _reservation(session)
        assert ratings.can_rate(reservation, None, CLOCK) is True
        rating = await ratings.rate(session, user, reservation.id, 5, None, CLOCK)
        assert ratings.can_rate(reservation, rating, CLOCK) is False  # already rated
        by_id = await ratings.map_for_user(session, user)
        assert by_id[reservation.id].stars == 5
