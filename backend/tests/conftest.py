"""Shared fixtures. Tests run against real PostgreSQL (CLAUDE.md).

`session` gives an AsyncSession bound to a throwaway database whose schema is created
from the models; each test runs in a transaction that is rolled back afterwards.
"""

import asyncio
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401  (registers tables on Base.metadata)
from app.db import Base
from tests.dbutil import create_database, db_url, drop_database

CONSTRAINT_DB = "surplus_constraint_test"


@pytest.fixture(scope="session")
def constraint_db() -> AsyncIterator[str]:
    asyncio.run(create_database(CONSTRAINT_DB))

    async def _create_schema() -> None:
        engine = create_async_engine(db_url(CONSTRAINT_DB))
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await engine.dispose()

    asyncio.run(_create_schema())
    yield db_url(CONSTRAINT_DB)
    asyncio.run(drop_database(CONSTRAINT_DB))


@pytest_asyncio.fixture
async def session(constraint_db: str) -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(constraint_db)
    conn = await engine.connect()
    trans = await conn.begin()
    factory = async_sessionmaker(bind=conn, expire_on_commit=False, class_=AsyncSession)
    sess = factory()
    try:
        yield sess
    finally:
        await sess.close()
        if trans.is_active:
            await trans.rollback()
        await conn.close()
        await engine.dispose()
