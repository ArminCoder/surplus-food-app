"""M4 offer service: daily creation (rules 2, 3), quantity floor (11), cancel (12)."""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, time

import pytest
import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.clock import FixedClock
from app.core.errors import AppError
from app.db import Base
from app.models import Offer, Partner, Reservation, Store, User, WeeklyPlan
from app.services import offers
from tests.dbutil import create_database, db_url, drop_database

OFFERS_DB = "surplus_offers_test"
# A fixed Monday morning (2026-11-30 is a Monday); local Sarajevo date drives the weekday.
CLOCK = FixedClock(datetime(2026, 11, 30, 9, 0, tzinfo=UTC))


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker]:
    await create_database(OFFERS_DB)
    engine = create_async_engine(db_url(OFFERS_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(OFFERS_DB)


class FakeSms:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, message: str) -> None:
        self.sent.append((to, message))


def _today_weekday() -> int:
    return offers._local_date(CLOCK).weekday()


async def _partner(session: AsyncSession, *, active: bool = True) -> Partner:
    p = Partner(
        name=f"P-{uuid.uuid4().hex[:8]}",
        contact_name="Kontakt",
        contact_phone="+38733000000",
        contact_email="c@example.com",
        free_until=date(2026, 1, 1),
        active=active,
    )
    session.add(p)
    await session.flush()
    return p


async def _store(session: AsyncSession, partner: Partner, *, active: bool = True) -> Store:
    s = Store(
        partner_id=partner.id,
        name=f"S-{uuid.uuid4().hex[:8]}",
        address="Adresa 1",
        municipality="Centar",
        lat=43.85,
        lng=18.42,
        category="bakery",
        active=active,
    )
    session.add(s)
    await session.flush()
    return s


async def _plan(
    session: AsyncSession, store: Store, *, weekday: int, quantity: int = 5, active: bool = True
) -> WeeklyPlan:
    plan = WeeklyPlan(
        store_id=store.id,
        weekday=weekday,
        quantity=quantity,
        price=400,
        original_value=1200,
        pickup_start=time(18, 0),
        pickup_end=time(20, 0),
        bag_description="Mix peciva",
        active=active,
    )
    session.add(plan)
    await session.flush()
    return plan


async def test_create_daily_offers_is_idempotent(factory: async_sessionmaker) -> None:
    async with factory() as session:
        store = await _store(session, await _partner(session))
        await _plan(session, store, weekday=_today_weekday())
        await session.commit()

    async with factory() as session:
        assert await offers.create_daily_offers(session, CLOCK) == 1
    async with factory() as session:
        assert await offers.create_daily_offers(session, CLOCK) == 0  # rule 2: skip existing

    async with factory() as session:
        assert await session.scalar(select(func.count()).select_from(Offer)) == 1


async def test_plan_edit_same_day_does_not_change_today_offer(factory: async_sessionmaker) -> None:
    async with factory() as session:
        store = await _store(session, await _partner(session))
        plan = await _plan(session, store, weekday=_today_weekday(), quantity=5)
        await session.commit()
        plan_id = plan.id

    async with factory() as session:
        await offers.create_daily_offers(session, CLOCK)

    # Change the plan the same day, then re-run the job.
    async with factory() as session:
        plan = await session.get(WeeklyPlan, plan_id)
        plan.quantity = 99
        await session.commit()
    async with factory() as session:
        assert await offers.create_daily_offers(session, CLOCK) == 0

    async with factory() as session:
        offer = await session.scalar(select(Offer))
        assert offer.quantity_total == 5  # rule 3: today's offer is untouched


async def test_inactive_partner_store_or_plan_gets_no_offer(factory: async_sessionmaker) -> None:
    wd = _today_weekday()
    async with factory() as session:
        inactive_partner_store = await _store(session, await _partner(session, active=False))
        await _plan(session, inactive_partner_store, weekday=wd)

        active_partner = await _partner(session)
        inactive_store = await _store(session, active_partner, active=False)
        await _plan(session, inactive_store, weekday=wd)

        active_store = await _store(session, active_partner)
        await _plan(session, active_store, weekday=wd, active=False)
        await session.commit()

    async with factory() as session:
        assert await offers.create_daily_offers(session, CLOCK) == 0


async def test_set_quantity_below_reserved_is_refused(factory: async_sessionmaker) -> None:
    async with factory() as session:
        store = await _store(session, await _partner(session))
        offer = Offer(
            store_id=store.id,
            date=offers._local_date(CLOCK),
            quantity_total=5,
            quantity_reserved=3,
            price=400,
            original_value=1200,
            pickup_start=datetime(2026, 11, 30, 18, 0, tzinfo=UTC),
            pickup_end=datetime(2026, 11, 30, 20, 0, tzinfo=UTC),
            bag_description="Mix",
        )
        session.add(offer)
        await session.commit()

        with pytest.raises(AppError) as exc:
            await offers.set_offer_quantity(session, offer, 2)
        assert exc.value.code == "below_reserved"

        updated = await offers.set_offer_quantity(session, offer, 4)
        assert updated.quantity_total == 4


async def test_cancel_offer_flips_reservations_and_texts(factory: async_sessionmaker) -> None:
    sms = FakeSms()
    async with factory() as session:
        store = await _store(session, await _partner(session))
        user = User(phone="+38761234567", name="Test")
        session.add(user)
        offer = Offer(
            store_id=store.id,
            date=offers._local_date(CLOCK),
            quantity_total=5,
            quantity_reserved=2,
            price=400,
            original_value=1200,
            pickup_start=datetime(2026, 11, 30, 18, 0, tzinfo=UTC),
            pickup_end=datetime(2026, 11, 30, 20, 0, tzinfo=UTC),
            bag_description="Mix",
        )
        session.add(offer)
        await session.flush()
        session.add(
            Reservation(
                offer_id=offer.id,
                user_id=user.id,
                quantity=2,
                pickup_code="ABCDE",
                status="reserved",
                price_snapshot=400,
            )
        )
        await session.commit()

        await offers.cancel_offer_today(session, offer, sms, CLOCK)

        assert offer.status == "cancelled"
        assert offer.quantity_reserved == 0
        reservation = await session.scalar(select(Reservation))
        assert reservation.status == "cancelled_by_partner"
        assert reservation.cancelled_at is not None
        assert len(sms.sent) == 1
        assert sms.sent[0][0] == "+38761234567"

        # Cancelling again is refused: the offer is no longer active (rule 12).
        with pytest.raises(AppError) as exc:
            await offers.cancel_offer_today(session, offer, sms, CLOCK)
        assert exc.value.code == "offer_not_active"
