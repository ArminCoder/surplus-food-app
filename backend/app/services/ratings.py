"""Ratings for a picked-up reservation (BRIEF rule 20).

A user can rate only their own ``picked_up`` reservation, once, and within
RATING_WINDOW_DAYS of the pickup. Time comes from the Clock.
"""

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import settings
from app.core.errors import AppError
from app.models import Rating, Reservation, User

MIN_STARS = 1
MAX_STARS = 5


def _window() -> timedelta:
    return timedelta(days=settings.RATING_WINDOW_DAYS)


def can_rate(reservation: Reservation, rating: Rating | None, clock: Clock) -> bool:
    """Whether this reservation is still open to a first rating (rule 20)."""
    if rating is not None or reservation.status != "picked_up" or reservation.picked_up_at is None:
        return False
    return clock.now() <= reservation.picked_up_at + _window()


async def get_for_reservation(session: AsyncSession, reservation_id: uuid.UUID) -> Rating | None:
    return await session.scalar(select(Rating).where(Rating.reservation_id == reservation_id))


async def map_for_user(session: AsyncSession, user: User) -> dict[uuid.UUID, Rating]:
    """All of the user's ratings, keyed by reservation id, for list rendering."""
    rows = await session.scalars(
        select(Rating)
        .join(Reservation, Reservation.id == Rating.reservation_id)
        .where(Reservation.user_id == user.id)
    )
    return {rating.reservation_id: rating for rating in rows}


async def rate(
    session: AsyncSession,
    user: User,
    reservation_id: uuid.UUID,
    stars: int,
    comment: str | None,
    clock: Clock,
) -> Rating:
    if stars < MIN_STARS or stars > MAX_STARS:
        raise AppError("invalid_stars", "Ocjena mora biti od 1 do 5.", 422)

    reservation = await session.get(Reservation, reservation_id)
    if reservation is None or reservation.user_id != user.id:
        raise AppError("reservation_not_found", "Rezervacija nije pronađena.", 404)
    if reservation.status != "picked_up" or reservation.picked_up_at is None:
        raise AppError("not_picked_up", "Možete ocijeniti samo preuzetu rezervaciju.", 409)
    if clock.now() > reservation.picked_up_at + _window():
        raise AppError("rating_too_late", "Rok za ocjenu je istekao.", 409)

    existing = await get_for_reservation(session, reservation_id)
    if existing is not None:
        raise AppError("already_rated", "Već ste ocijenili ovu rezervaciju.", 409)

    rating = Rating(
        reservation_id=reservation.id,
        stars=stars,
        comment=comment.strip() if comment and comment.strip() else None,
    )
    session.add(rating)
    await session.commit()
    return rating
