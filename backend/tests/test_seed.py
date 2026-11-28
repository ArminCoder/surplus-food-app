"""M2 "Done when": seed runs twice without errors or duplicates."""

from collections.abc import AsyncIterator

import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.cli import _seed
from app.db import Base
from app.models import Offer, Partner, Store, User, WeeklyPlan
from tests.dbutil import create_database, db_url, drop_database

SEED_DB = "surplus_seed_test"


@pytest_asyncio.fixture
async def seed_factory() -> AsyncIterator[async_sessionmaker]:
    await create_database(SEED_DB)
    engine = create_async_engine(db_url(SEED_DB))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()
        await drop_database(SEED_DB)


async def test_seed_twice_is_idempotent(seed_factory: async_sessionmaker) -> None:
    await _seed(session_factory=seed_factory)
    second = await _seed(session_factory=seed_factory)

    # The second run must create nothing new.
    assert second == {"partners": 0, "stores": 0, "staff": 0, "plans": 0, "offers": 0, "users": 0}

    async with seed_factory() as s:
        assert await s.scalar(select(func.count()).select_from(Partner)) == 6
        assert await s.scalar(select(func.count()).select_from(Store)) == 6
        assert await s.scalar(select(func.count()).select_from(User)) == 3
        assert await s.scalar(select(func.count()).select_from(WeeklyPlan)) == 42
        assert await s.scalar(select(func.count()).select_from(Offer)) == 6
