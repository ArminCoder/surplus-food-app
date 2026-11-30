"""Account deletion (BRIEF rule 21).

Refused while the user has an open (``reserved``) reservation or an active block.
On delete: clear phone and name, set ``deleted_at``, and keep the reservation rows so
partner statements stay correct. Sessions end when the router clears the auth cookies.
"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.errors import AppError
from app.models import Reservation, User


async def delete_me(session: AsyncSession, user: User, clock: Clock) -> User:
    now = clock.now()

    if user.blocked_until is not None and user.blocked_until > now:
        raise AppError(
            "cannot_delete_account",
            "Nalog se ne može obrisati dok je blokiran.",
            409,
        )

    open_count = await session.scalar(
        select(func.count())
        .select_from(Reservation)
        .where(Reservation.user_id == user.id, Reservation.status == "reserved")
    )
    if int(open_count or 0) > 0:
        raise AppError(
            "cannot_delete_account",
            "Nalog se ne može obrisati dok imate aktivnu rezervaciju.",
            409,
        )

    user.phone = None
    user.name = None
    user.deleted_at = now
    await session.commit()
    return user
