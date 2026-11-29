"""Console SMS provider: logs the message instead of sending it (dev and tests)."""

import logging

from app.sms.base import mask_phone

logger = logging.getLogger("sms")


class ConsoleSmsProvider:
    def send(self, to: str, message: str) -> None:
        # Never log the full number; the body may carry a login code so keep it short.
        logger.info("SMS to %s (%d chars)", mask_phone(to), len(message))
