"""Placeholder HTTP SMS provider (BRIEF section 7).

Driven by SMS_HTTP_URL / SMS_HTTP_API_KEY config. The real provider is not chosen
yet, so sending raises until one is wired in. Do not pick or sign up for a provider.
"""

from app.core.config import settings


class HttpSmsProvider:
    def __init__(self) -> None:
        self.url = settings.SMS_HTTP_URL
        self.api_key = settings.SMS_HTTP_API_KEY

    def send(self, to: str, message: str) -> None:
        raise NotImplementedError(
            "No SMS provider is configured yet. Set SMS_PROVIDER=console in dev, "
            "or implement HttpSmsProvider once a provider is chosen."
        )
