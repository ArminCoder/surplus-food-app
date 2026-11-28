"""Helpers to create and drop throwaway PostgreSQL databases for tests."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings


def server_url() -> str:
    """URL to the maintenance 'postgres' database on the same server."""
    return settings.DATABASE_URL.rsplit("/", 1)[0] + "/postgres"


def db_url(name: str) -> str:
    return settings.DATABASE_URL.rsplit("/", 1)[0] + "/" + name


async def create_database(name: str) -> None:
    engine = create_async_engine(server_url(), isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as conn:
            await conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            await conn.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        await engine.dispose()


async def drop_database(name: str) -> None:
    engine = create_async_engine(server_url(), isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as conn:
            await conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    finally:
        await engine.dispose()
