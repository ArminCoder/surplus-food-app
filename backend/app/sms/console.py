"""Console SMS provider: the dev/test SMS channel (BRIEF section 7).

It stands in for a real SMS gateway, so it prints the message (including the login
code) the way an SMS would deliver it — that is the whole point in dev. The phone
number is still masked, per BRIEF section 10's rule against logging full numbers.
The application's own structured logs never carry codes; only this stand-in does.
"""

import logging

from app.sms.base import mask_phone

logger = logging.getLogger("sms")


class ConsoleSmsProvider:
    def send(self, to: str, message: str) -> None:
        logger.info("SMS to %s: %s", mask_phone(to), message)
