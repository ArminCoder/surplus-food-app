"""Background worker entry point (APScheduler).

Jobs:
  - create today's offers from active weekly plans, daily at DAILY_OFFER_HOUR_LOCAL
    local time and once when the worker starts, so a worker that was down at 05:00
    still creates the day's offers (BRIEF rule 2).
  - mark no-shows and close ended offers every NO_SHOW_JOB_INTERVAL_MINUTES (BRIEF rule 15).

Run with: ``python -m app.jobs.worker``
"""

import asyncio
import logging
import signal
from collections.abc import Awaitable, Callable
from types import FrameType
from typing import TypeVar

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.clock import RealClock
from app.core.config import settings
from app.services import offers

T = TypeVar("T")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("worker")


async def _with_session(fn: Callable[[AsyncSession], Awaitable[T]]) -> T:
    """Open a dedicated engine/session for this run (each run gets its own event loop)."""
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            return await fn(session)
    finally:
        await engine.dispose()


def run_daily_offers() -> None:
    """Sync APScheduler callback: create today's offers from active plans (rule 2)."""
    try:
        created = asyncio.run(_with_session(lambda s: offers.create_daily_offers(s, RealClock())))
        logger.info("Daily offers job: created %d offer(s)", created)
    except Exception:  # noqa: BLE001 - a job failure must not kill the scheduler
        logger.exception("Daily offers job failed")


def run_no_show_job() -> None:
    """Sync APScheduler callback: mark no-shows and close ended offers (rule 15)."""
    try:
        counts = asyncio.run(_with_session(lambda s: offers.run_no_show_job(s, RealClock())))
        logger.info(
            "No-show job: %d no-show(s), %d offer(s) closed", counts["no_shows"], counts["ended"]
        )
    except Exception:  # noqa: BLE001 - a job failure must not kill the scheduler
        logger.exception("No-show job failed")


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone=settings.TIMEZONE)
    scheduler.add_job(
        run_daily_offers,
        CronTrigger(hour=settings.DAILY_OFFER_HOUR_LOCAL, minute=0),
        id="create_daily_offers",
        replace_existing=True,
    )
    scheduler.add_job(
        run_no_show_job,
        IntervalTrigger(minutes=settings.NO_SHOW_JOB_INTERVAL_MINUTES),
        id="no_show_job",
        replace_existing=True,
    )
    return scheduler


def main() -> None:
    scheduler = build_scheduler()

    def _shutdown(signum: int, frame: FrameType | None) -> None:
        logger.info("Worker shutting down (signal %s)", signum)
        scheduler.shutdown(wait=False)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    logger.info(
        "Worker started for %s (tz=%s). Daily offers at %02d:00, no-show job every %d min.",
        settings.APP_NAME,
        settings.TIMEZONE,
        settings.DAILY_OFFER_HOUR_LOCAL,
        settings.NO_SHOW_JOB_INTERVAL_MINUTES,
    )
    # Run both once at startup so a worker that was down still catches up.
    run_daily_offers()
    run_no_show_job()
    scheduler.start()


if __name__ == "__main__":
    main()
