"""User block rules (BRIEF rules 16, 17).

Automatic blocks come from no-shows and may be lifted by an undo; admin blocks are
set by hand and are never lifted automatically. Block numbers come from config.
Callers inside a pickup/undo/job transaction commit; the admin helpers commit here.
"""

import uuid
from datetime import timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import settings
from app.core.errors import AppError
from app.models import Offer, Reservation, User

TZ = ZoneInfo(settings.TIMEZONE)

AUTO = "auto"
ADMIN = "admin"


async def list_users(session: AsyncSession) -> list[User]:
    """All non-deleted users, newest first (admin view)."""
    return list(
        await session.scalars(
            select(User).where(User.deleted_at.is_(None)).order_by(User.created_at.desc())
        )
    )


async def get_user(session: AsyncSession, user_id: uuid.UUID) -> User:
    user = await session.get(User, user_id)
    if user is None or user.deleted_at is not None:
        raise AppError("user_not_found", "Korisnik nije pronađen.", 404)
    return user


async def recent_no_show_count(session: AsyncSession, user: User, clock: Clock) -> int:
    """No-shows for this user within the window, counted by offer date (rule 16)."""
    since = clock.now().astimezone(TZ).date() - timedelta(days=settings.NO_SHOW_WINDOW_DAYS)
    total = await session.scalar(
        select(func.count())
        .select_from(Reservation)
        .join(Offer, Offer.id == Reservation.offer_id)
        .where(
            Reservation.user_id == user.id,
            Reservation.status == "no_show",
            Offer.date >= since,
        )
    )
    return int(total or 0)


async def apply_auto_block_if_needed(session: AsyncSession, user: User, clock: Clock) -> None:
    """Block for BLOCK_DAYS once the user reaches the no-show threshold (rule 16).

    An active admin block takes precedence and is left untouched (rule 17).
    """
    if (
        user.block_source == ADMIN
        and user.blocked_until is not None
        and user.blocked_until > clock.now()
    ):
        return
    if await recent_no_show_count(session, user, clock) >= settings.NO_SHOW_BLOCK_THRESHOLD:
        user.blocked_until = clock.now() + timedelta(days=settings.BLOCK_DAYS)
        user.block_source = AUTO
        user.block_reason = "Dva nedolaska u 30 dana."


async def maybe_lift_auto_block(session: AsyncSession, user: User, clock: Clock) -> None:
    """Lift an automatic block once the user is back under the threshold (rule 14)."""
    if (
        user.block_source == AUTO
        and await recent_no_show_count(session, user, clock) < settings.NO_SHOW_BLOCK_THRESHOLD
    ):
        user.blocked_until = None
        user.block_reason = None
        user.block_source = None


async def admin_block(
    session: AsyncSession, user: User, clock: Clock, reason: str | None = None
) -> User:
    """Admin block (rule 17): never lifted by an undo."""
    user.blocked_until = clock.now() + timedelta(days=settings.BLOCK_DAYS)
    user.block_source = ADMIN
    user.block_reason = reason or "Blokiran od administratora."
    await session.commit()
    return user


async def admin_unblock(session: AsyncSession, user: User) -> User:
    user.blocked_until = None
    user.block_reason = None
    user.block_source = None
    await session.commit()
    return user
