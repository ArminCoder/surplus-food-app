"""SMS providers and the factory that picks one from config."""

from functools import lru_cache

from app.core.config import settings
from app.sms.base import SmsProvider
from app.sms.console import ConsoleSmsProvider
from app.sms.http import HttpSmsProvider


@lru_cache
def get_sms_provider() -> SmsProvider:
    if settings.SMS_PROVIDER == "http":
        return HttpSmsProvider()
    return ConsoleSmsProvider()


__all__ = ["SmsProvider", "ConsoleSmsProvider", "HttpSmsProvider", "get_sms_provider"]
