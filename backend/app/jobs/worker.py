"""Background worker entry point (APScheduler).

M1: an empty scheduler that starts and idles so the Docker service runs. Real jobs
are registered in later milestones:
  - create today's offers from weekly plans, daily at 05:00 local and once at startup (rule 2)
  - mark no-shows and close ended offers every 10 minutes (rule 15)

Run with: ``python -m app.jobs.worker``
"""

import logging
import signal
from types import FrameType

from apscheduler.schedulers.blocking import BlockingScheduler

from app.core.config import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("worker")


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone=settings.TIMEZONE)
    # Jobs are registered here in later milestones.
    return scheduler


def main() -> None:
    scheduler = build_scheduler()

    def _shutdown(signum: int, frame: FrameType | None) -> None:
        logger.info("Worker shutting down (signal %s)", signum)
        scheduler.shutdown(wait=False)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    logger.info(
        "Worker started for %s (tz=%s). No jobs registered yet.",
        settings.APP_NAME,
        settings.TIMEZONE,
    )
    scheduler.start()


if __name__ == "__main__":
    main()
