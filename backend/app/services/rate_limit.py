"""PostgreSQL-backed rate limiting (BRIEF rule 18). Counted in the database, not memory."""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.models import RateLimitHit


async def count_recent(session: AsyncSession, key: str, window_seconds: int, clock: Clock) -> int:
    since = clock.now() - timedelta(seconds=window_seconds)
    total = await session.scalar(
        select(func.count())
        .select_from(RateLimitHit)
        .where(RateLimitHit.key == key, RateLimitHit.created_at >= since)
    )
    return int(total or 0)


async def record(session: AsyncSession, key: str, clock: Clock) -> None:
    session.add(RateLimitHit(key=key, created_at=clock.now()))
    await session.flush()
