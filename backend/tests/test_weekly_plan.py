"""M4 weekly plan: PUT upsert/delete and rule-1 validation."""

import uuid
from collections.abc import AsyncIterator
from datetime import date, time

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.errors import AppError
from app.db import Base
from app.models import Partner, Store
from app.schemas.partner import WeeklyPlanRow
from app.services import offers
from tests.dbutil import create_database, db_url, drop_database

PLAN_DB = "surplus_weekly_plan_test"


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker]:
    await create_database(PLAN_DB)
    engine = create_async_engine(db_url(PLAN_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(PLAN_DB)


async def _store(session: AsyncSession) -> Store:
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
    await session.commit()
    return store


def _row(weekday: int, **over) -> WeeklyPlanRow:
    data = {
        "weekday": weekday,
        "quantity": 5,
        "price": 400,
        "original_value": 1200,
        "pickup_start": time(18, 0),
        "pickup_end": time(20, 0),
        "bag_description": "Mix",
        "active": True,
    }
    data.update(over)
    return WeeklyPlanRow(**data)


async def test_put_upserts_and_deletes(factory: async_sessionmaker) -> None:
    async with factory() as session:
        store = await _store(session)

        await offers.put_weekly_plan(session, store, [_row(0), _row(1), _row(2)])
        plan = await offers.get_weekly_plan(session, store)
        assert [p.weekday for p in plan] == [0, 1, 2]

        # Re-put a different set: 0 is updated, 1 and 2 dropped, 3 inserted.
        await offers.put_weekly_plan(session, store, [_row(0, quantity=9), _row(3)])
        plan = await offers.get_weekly_plan(session, store)
        assert [p.weekday for p in plan] == [0, 3]
        assert next(p for p in plan if p.weekday == 0).quantity == 9


async def test_put_rejects_invalid_rows(factory: async_sessionmaker) -> None:
    async with factory() as session:
        store = await _store(session)

        for bad in (
            _row(0, price=1200, original_value=1200),  # price not lower
            _row(0, quantity=0),  # below 1
            _row(0, pickup_start=time(20, 0), pickup_end=time(18, 0)),  # end before start
        ):
            with pytest.raises(AppError) as exc:
                await offers.put_weekly_plan(session, store, [bad])
            assert exc.value.code == "invalid_plan"
