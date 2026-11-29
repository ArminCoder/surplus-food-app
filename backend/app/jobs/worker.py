"""Background worker entry point (APScheduler).

Jobs:
  - create today's offers from active weekly plans, daily at DAILY_OFFER_HOUR_LOCAL
    local time and once when the worker starts, so a worker that was down at 05:00
    still creates the day's offers (BRIEF rule 2).

Later milestones add: mark no-shows and close ended offers every 10 minutes (M6).

Run with: ``python -m app.jobs.worker``
"""

import asyncio
import logging
import signal
from types import FrameType

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.clock import RealClock
from app.core.config import settings
from app.services import offers

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("worker")


async def _create_daily_offers() -> int:
    """Open a dedicated engine/session for this run (each run gets its own event loop)."""
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            return await offers.create_daily_offers(session, RealClock())
    finally:
        await engine.dispose()


def run_daily_offers() -> None:
    """Sync APScheduler callback: runs the async offer-creation job."""
    try:
        created = asyncio.run(_create_daily_offers())
        logger.info("Daily offers job: created %d offer(s)", created)
    except Exception:  # noqa: BLE001 - a job failure must not kill the scheduler
        logger.exception("Daily offers job failed")


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone=settings.TIMEZONE)
    scheduler.add_job(
        run_daily_offers,
        CronTrigger(hour=settings.DAILY_OFFER_HOUR_LOCAL, minute=0),
        id="create_daily_offers",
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
        "Worker started for %s (tz=%s). Daily offers at %02d:00.",
        settings.APP_NAME,
        settings.TIMEZONE,
        settings.DAILY_OFFER_HOUR_LOCAL,
    )
    # Run once at startup so a worker that missed 05:00 still creates today's offers.
    run_daily_offers()
    scheduler.start()


if __name__ == "__main__":
    main()
