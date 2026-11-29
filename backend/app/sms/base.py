"""SMS provider interface (BRIEF section 7).

SMS is sent in only two cases: login codes (M5) and when a partner cancels an
offer (M4). The real provider is not chosen yet, so production uses a placeholder.
"""

from typing import Protocol


class SmsProvider(Protocol):
    def send(self, to: str, message: str) -> None:
        """Send one SMS. Implementations must never log the full phone number or
        message body in a way that leaks the login code (BRIEF section 10)."""
        ...


def mask_phone(phone: str) -> str:
    """Hide all but the last two digits, e.g. ``+387...95`` for logs."""
    if len(phone) <= 2:
        return "*" * len(phone)
    return phone[:4] + "…" + phone[-2:] if len(phone) > 6 else "…" + phone[-2:]
