"""M8 account deletion (BRIEF rule 21)."""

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
from app.services import accounts
from tests.dbutil import create_database, db_url, drop_database

ACCOUNTS_DB = "surplus_accounts_test"
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
CLOCK = FixedClock(NOW)
TODAY = date(2026, 11, 30)


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker]:
    await create_database(ACCOUNTS_DB)
    engine = create_async_engine(db_url(ACCOUNTS_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(ACCOUNTS_DB)


async def _user_with_reservation(
    session: AsyncSession, *, status: str = "picked_up"
) -> tuple[User, uuid.UUID]:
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
        picked_up_at=NOW if status == "picked_up" else None,
    )
    session.add(reservation)
    await session.commit()
    return user, reservation.id


async def test_delete_refused_with_open_reservation(factory: async_sessionmaker) -> None:
    async with factory() as session:
        user, _ = await _user_with_reservation(session, status="reserved")
        with pytest.raises(AppError) as exc:
            await accounts.delete_me(session, user, CLOCK)
        assert exc.value.code == "cannot_delete_account"


async def test_delete_refused_with_active_block(factory: async_sessionmaker) -> None:
    async with factory() as session:
        user = User(phone="+38761000000", name="Blocked")
        user.blocked_until = NOW + timedelta(days=5)
        session.add(user)
        await session.commit()
        with pytest.raises(AppError) as exc:
            await accounts.delete_me(session, user, CLOCK)
        assert exc.value.code == "cannot_delete_account"


async def test_delete_clears_pii_and_keeps_reservations(factory: async_sessionmaker) -> None:
    async with factory() as session:
        user, reservation_id = await _user_with_reservation(session, status="picked_up")
        deleted = await accounts.delete_me(session, user, CLOCK)
        assert deleted.phone is None
        assert deleted.name is None
        assert deleted.deleted_at == NOW
        # The reservation row survives so statements stay correct.
        kept = await session.get(Reservation, reservation_id)
        assert kept is not None
        assert kept.user_id == user.id


async def test_expired_block_does_not_block_delete(factory: async_sessionmaker) -> None:
    async with factory() as session:
        user = User(phone="+38761000001", name="Expired")
        user.blocked_until = NOW - timedelta(days=1)  # already lifted
        session.add(user)
        await session.commit()
        deleted = await accounts.delete_me(session, user, CLOCK)
        assert deleted.deleted_at == NOW
