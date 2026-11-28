"""Authentication services. M3 covers admin login with a PostgreSQL rate limit."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import settings
from app.core.errors import AppError
from app.core.security import verify_password
from app.models import Admin
from app.services import rate_limit

_HOUR = 3600


async def authenticate_admin(
    session: AsyncSession, email: str, password: str, clock: Clock
) -> Admin:
    """Return the admin on valid credentials, else raise AppError.

    At most LOGIN_MAX_FAILED_PER_EMAIL_PER_HOUR failed tries per email per hour
    (BRIEF rule 18). Only failed attempts are counted.
    """
    email = email.strip().lower()
    key = f"adminlogin:email:{email}"

    recent_failures = await rate_limit.count_recent(session, key, _HOUR, clock)
    if recent_failures >= settings.LOGIN_MAX_FAILED_PER_EMAIL_PER_HOUR:
        raise AppError("too_many_attempts", "Previše pokušaja. Pokušajte kasnije.", 429)

    admin = await session.scalar(select(Admin).where(Admin.email == email))
    if admin is None or not verify_password(password, admin.password_hash):
        await rate_limit.record(session, key, clock)
        await session.commit()  # persist the failed attempt even though we reject
        raise AppError("invalid_credentials", "Pogrešan email ili lozinka.", 401)

    return admin
