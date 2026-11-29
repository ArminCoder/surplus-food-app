"""Phone OTP login (BRIEF rules 18, 19).

A login code has 6 digits, lasts OTP_TTL_MINUTES and allows OTP_MAX_ATTEMPTS tries.
Only phone numbers with an allowed prefix are accepted. Code counts per phone and
per IP are limited and counted in PostgreSQL. Only a hash of the code is stored.
SMS goes through the injected provider (ConsoleSmsProvider in dev/tests).
"""

import secrets
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import settings
from app.core.errors import AppError
from app.core.security import hash_password, verify_password
from app.models import OtpCode, User
from app.services import rate_limit
from app.sms.base import SmsProvider

_HOUR = 3600


def normalize_phone(phone: str) -> str:
    return phone.replace(" ", "").strip()


def _has_allowed_prefix(phone: str) -> bool:
    return any(phone.startswith(p) for p in settings.phone_prefix_list)


async def request_otp(
    session: AsyncSession, phone: str, ip: str, clock: Clock, sms: SmsProvider
) -> None:
    """Issue a login code for a phone. Never reveals whether the phone exists."""
    phone = normalize_phone(phone)
    if not _has_allowed_prefix(phone):
        raise AppError("phone_not_allowed", "Broj telefona nije podržan.", 422)

    phone_key = f"otp:phone:{phone}"
    ip_key = f"otp:ip:{ip}"
    if (
        await rate_limit.count_recent(session, phone_key, _HOUR, clock)
        >= settings.OTP_MAX_PER_PHONE_PER_HOUR
    ):
        raise AppError("too_many_codes", "Previše kodova. Pokušajte kasnije.", 429)
    if (
        await rate_limit.count_recent(session, ip_key, _HOUR, clock)
        >= settings.OTP_MAX_PER_IP_PER_HOUR
    ):
        raise AppError("too_many_codes", "Previše kodova. Pokušajte kasnije.", 429)

    code = f"{secrets.randbelow(10**settings.OTP_LENGTH):0{settings.OTP_LENGTH}d}"
    session.add(
        OtpCode(
            phone=phone,
            ip=ip,
            code_hash=hash_password(code),
            expires_at=clock.now() + timedelta(minutes=settings.OTP_TTL_MINUTES),
            attempts=0,
        )
    )
    await rate_limit.record(session, phone_key, clock)
    await rate_limit.record(session, ip_key, clock)
    await session.commit()

    sms.send(phone, f"{settings.APP_NAME}: vaš kod je {code}")


async def verify_otp(session: AsyncSession, phone: str, code: str, clock: Clock) -> User:
    """Return the logged-in user on a correct, unexpired code, else raise AppError."""
    phone = normalize_phone(phone)
    otp = await session.scalar(
        select(OtpCode)
        .where(OtpCode.phone == phone, OtpCode.expires_at > clock.now())
        .order_by(OtpCode.created_at.desc())
    )
    if otp is None:
        raise AppError("invalid_code", "Kod je netačan ili je istekao.", 401)
    if otp.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise AppError("too_many_attempts", "Previše pokušaja. Zatražite novi kod.", 429)

    otp.attempts += 1
    if not verify_password(code, otp.code_hash):
        await session.commit()  # persist the failed attempt
        raise AppError("invalid_code", "Kod je netačan ili je istekao.", 401)

    user = await session.scalar(select(User).where(User.phone == phone))
    if user is None:
        user = User(phone=phone)
        session.add(user)

    # Consume every code for this phone so it cannot be reused.
    await session.execute(delete(OtpCode).where(OtpCode.phone == phone))
    await session.commit()
    return user
