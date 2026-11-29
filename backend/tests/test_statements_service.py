"""M7 numbers and statements: monthly totals, CSV, and today's dashboard."""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.clock import FixedClock
from app.core.errors import AppError
from app.db import Base
from app.models import Offer, Partner, Reservation, Store, User
from app.services import statements
from tests.dbutil import create_database, db_url, drop_database

STMT_DB = "surplus_statements_test"
MONTH = "2026-11"


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker]:
    await create_database(STMT_DB)
    engine = create_async_engine(db_url(STMT_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(STMT_DB)


async def _partner(session: AsyncSession, name: str, *, free_until: date) -> Partner:
    partner = Partner(
        name=name,
        contact_name="K",
        contact_phone="+38733000000",
        contact_email="c@example.com",
        fee_per_bag=100,
        free_until=free_until,
    )
    session.add(partner)
    await session.flush()
    return partner


async def _store(session: AsyncSession, partner: Partner) -> Store:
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
    session: AsyncSession, store: Store, *, day: date, total: int, reserved: int = 0
) -> Offer:
    offer = Offer(
        store_id=store.id,
        date=day,
        quantity_total=total,
        quantity_reserved=reserved,
        price=400,
        original_value=1200,
        pickup_start=datetime(day.year, day.month, day.day, 17, 0, tzinfo=UTC),
        pickup_end=datetime(day.year, day.month, day.day, 19, 0, tzinfo=UTC),
        bag_description="Mix",
    )
    session.add(offer)
    await session.flush()
    return offer


async def _user(session: AsyncSession) -> User:
    user = User(phone=f"+387{uuid.uuid4().int % 10**9:09d}", name="U")
    session.add(user)
    await session.flush()
    return user


async def _res(
    session: AsyncSession,
    offer: Offer,
    user: User,
    *,
    status: str,
    qty: int,
    price: int = 400,
    fee: int | None = None,
) -> Reservation:
    reservation = Reservation(
        offer_id=offer.id,
        user_id=user.id,
        quantity=qty,
        pickup_code=uuid.uuid4().hex[:5].upper(),
        status=status,
        price_snapshot=price,
        fee_snapshot=fee,
    )
    session.add(reservation)
    await session.flush()
    return reservation


async def test_partner_stats(factory: async_sessionmaker) -> None:
    async with factory() as session:
        partner = await _partner(session, "Pekara Čaršija", free_until=date(2026, 10, 31))
        store = await _store(session, partner)
        user = await _user(session)

        o1 = await _offer(session, store, day=date(2026, 11, 10), total=5)
        await _res(session, o1, user, status="picked_up", qty=2, price=400, fee=200)
        await _res(session, o1, await _user(session), status="no_show", qty=1)
        await _res(session, o1, await _user(session), status="reserved", qty=1)
        await _res(session, o1, await _user(session), status="cancelled_by_user", qty=1)

        o2 = await _offer(session, store, day=date(2026, 11, 20), total=3)
        await _res(session, o2, await _user(session), status="picked_up", qty=1, price=500, fee=100)

        # Out of month — must be excluded.
        o3 = await _offer(session, store, day=date(2026, 10, 15), total=10)
        await _res(session, o3, await _user(session), status="picked_up", qty=3, price=400, fee=400)
        await session.commit()

        stats = await statements.partner_stats(session, partner.id, MONTH)
        assert stats == {
            "bags_offered": 8,  # 5 + 3 (o3 excluded)
            "bags_sold": 5,  # picked 2 + no_show 1 + reserved 1 + picked 1
            "bags_picked_up": 3,  # 2 + 1
            "bags_no_show": 1,
            "money_earned": 1300,  # 400*2 + 500*1
            "fee": 300,  # 200 + 100
        }


async def test_admin_statements_and_csv(factory: async_sessionmaker) -> None:
    async with factory() as session:
        a = await _partner(session, "Pekara Čaršija", free_until=date(2026, 10, 31))
        store = await _store(session, a)
        o = await _offer(session, store, day=date(2026, 11, 10), total=5)
        await _res(session, o, await _user(session), status="picked_up", qty=3, fee=100)
        await _partner(session, "Slastičarna Bez Prometa", free_until=date(2026, 10, 31))
        await session.commit()

        rows = await statements.admin_statements(session, MONTH)
        by_name = {r["partner_name"]: r for r in rows}
        assert by_name["Pekara Čaršija"]["bags_picked_up"] == 3
        assert by_name["Pekara Čaršija"]["fee_total"] == 100
        assert by_name["Slastičarna Bez Prometa"]["bags_picked_up"] == 0

        csv_bytes = statements.statements_csv(rows)
        assert csv_bytes.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM
        text = csv_bytes.decode("utf-8")
        assert "Pekara Čaršija" in text
        assert "1,00" in text  # 100 feninga fee


async def test_admin_dashboard(factory: async_sessionmaker) -> None:
    clock = FixedClock(datetime(2026, 11, 15, 12, 0, tzinfo=UTC))  # local date 2026-11-15
    async with factory() as session:
        partner = await _partner(session, "Pekara", free_until=date(2026, 10, 31))
        store = await _store(session, partner)
        offer = await _offer(session, store, day=date(2026, 11, 15), total=4, reserved=2)
        await _res(session, offer, await _user(session), status="picked_up", qty=1, fee=100)
        await _res(session, offer, await _user(session), status="no_show", qty=1)
        await session.commit()

        dash = await statements.admin_dashboard(session, clock)
        assert dash["active_offers"] == 1
        assert dash["bags_offered"] == 4
        assert dash["bags_reserved"] == 2
        assert dash["bags_picked_up"] == 1
        assert dash["bags_no_show"] == 1
        assert dash["no_show_rate"] == 0.5


def test_month_range_rejects_bad_month() -> None:
    with pytest.raises(AppError) as exc:
        statements.month_range("2026-13")
    assert exc.value.code == "invalid_month"
