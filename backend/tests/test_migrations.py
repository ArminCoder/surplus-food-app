"""M2 "Done when": alembic upgrade head and downgrade base both work."""

import asyncio
import os

from alembic import command
from alembic.config import Config
from tests.dbutil import create_database, db_url, drop_database

MIGRATION_DB = "surplus_migration_test"


def test_upgrade_head_then_downgrade_base() -> None:
    asyncio.run(create_database(MIGRATION_DB))
    os.environ["ALEMBIC_DATABASE_URL"] = db_url(MIGRATION_DB)
    try:
        config = Config("alembic.ini")
        command.upgrade(config, "head")
        command.downgrade(config, "base")
        command.upgrade(config, "head")  # and back up, to be sure
    finally:
        os.environ.pop("ALEMBIC_DATABASE_URL", None)
        asyncio.run(drop_database(MIGRATION_DB))
