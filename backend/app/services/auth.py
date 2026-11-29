"""Authentication services.

M3 covers admin login; M4 adds partner-staff login. Both enforce the per-email
failed-login limit from BRIEF rule 18, counted in PostgreSQL.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import settings
from app.core.errors import AppError
from app.core.security import verify_password
from app.models import Admin, PartnerStaff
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


async def authenticate_staff(
    session: AsyncSession, email: str, password: str, clock: Clock
) -> PartnerStaff:
    """Return the partner-staff account on valid credentials, else raise AppError.

    Same per-email limit as admins (BRIEF rule 18). An inactive account is treated
    as invalid credentials so we never leak which emails exist.
    """
    email = email.strip().lower()
    key = f"partnerlogin:email:{email}"

    recent_failures = await rate_limit.count_recent(session, key, _HOUR, clock)
    if recent_failures >= settings.LOGIN_MAX_FAILED_PER_EMAIL_PER_HOUR:
        raise AppError("too_many_attempts", "Previše pokušaja. Pokušajte kasnije.", 429)

    staff = await session.scalar(select(PartnerStaff).where(PartnerStaff.email == email))
    if staff is None or not staff.active or not verify_password(password, staff.password_hash):
        await rate_limit.record(session, key, clock)
        await session.commit()  # persist the failed attempt even though we reject
        raise AppError("invalid_credentials", "Pogrešan email ili lozinka.", 401)

    return staff
