"""Logging setup for the API process.

uvicorn configures only its own loggers, so the app's loggers (e.g. the dev SMS
channel) need a handler to reach stdout. We attach one to the "sms" logger
specifically, so we don't interfere with uvicorn's access logs.
"""

import logging
import sys

_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def setup_logging() -> None:
    logger = logging.getLogger("sms")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter(_FORMAT))
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
