"""Reserve and cancel rules for customers (BRIEF rules 4-10, 18).

All checks run inside a transaction that locks the offer row (``with_for_update``),
so two users can never take the last bag (rule 8). Time comes from the Clock.
"""

import secrets
import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import settings
from app.core.errors import AppError
from app.models import Offer, Reservation, Store, User
from app.services import rate_limit

# No look-alike characters (no 0/O, 1/I/L) — BRIEF section 5.
PICKUP_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
PICKUP_CODE_LEN = 5

_HOUR = 3600
_OPEN_STATES = ("reserved", "picked_up", "no_show")


def _reserve_cutoff() -> timedelta:
    return timedelta(minutes=settings.RESERVE_CUTOFF_MINUTES_BEFORE_END)


def _cancel_cutoff() -> timedelta:
    return timedelta(minutes=settings.CANCEL_CUTOFF_MINUTES_BEFORE_START)


def can_cancel(reservation: Reservation, offer: Offer, clock: Clock) -> bool:
    """A reserved bag can be cancelled up to CANCEL_CUTOFF before pickup starts (rule 10)."""
    return reservation.status == "reserved" and clock.now() <= offer.pickup_start - _cancel_cutoff()


def _new_pickup_code(taken: set[str]) -> str:
    while True:
        code = "".join(secrets.choice(PICKUP_ALPHABET) for _ in range(PICKUP_CODE_LEN))
        if code not in taken:
            return code


async def reserve(
    session: AsyncSession, user: User, offer_id: uuid.UUID, quantity: int, clock: Clock
) -> Reservation:
    now = clock.now()

    # Rule 18: cap reserve calls per user per hour.
    key = f"reserve:user:{user.id}"
    if (
        await rate_limit.count_recent(session, key, _HOUR, clock)
        >= settings.RESERVE_MAX_PER_USER_PER_HOUR
    ):
        raise AppError("too_many_requests", "Previše pokušaja. Pokušajte kasnije.", 429)
    await rate_limit.record(session, key, clock)

    # Rule 7: blocked users cannot reserve; show when the block ends.
    if user.blocked_until is not None and user.blocked_until > now:
        until = user.blocked_until.date().isoformat()
        raise AppError("user_blocked", f"Vaš nalog je blokiran do {until}.", 403)

    # Rule 5: 1 or 2 bags.
    if quantity < 1 or quantity > settings.MAX_BAGS_PER_RESERVATION:
        raise AppError("invalid_quantity", "Možete rezervisati 1 ili 2 kesice.", 422)

    # Rule 8: lock the offer row so capacity checks are serialized.
    offer = await session.scalar(select(Offer).where(Offer.id == offer_id).with_for_update())
    if offer is None:
        raise AppError("offer_not_found", "Ponuda nije pronađena.", 404)
    if offer.status != "active":
        raise AppError("offer_not_active", "Ponuda nije aktivna.", 409)

    # Rule 4: not after pickup_end minus the cutoff.
    if now >= offer.pickup_end - _reserve_cutoff():
        raise AppError("too_late_to_reserve", "Rezervacija za ovu ponudu je zatvorena.", 409)

    # Rule 5: one open reservation per user per offer (safe under the offer lock).
    existing = await session.scalar(
        select(Reservation.id).where(
            Reservation.offer_id == offer.id,
            Reservation.user_id == user.id,
            Reservation.status.in_(_OPEN_STATES),
        )
    )
    if existing is not None:
        raise AppError("already_reserved", "Već imate rezervaciju za ovu ponudu.", 409)

    # Rule 6: at most MAX_OPEN_RESERVATIONS open reservations at a time.
    open_count = await session.scalar(
        select(func.count())
        .select_from(Reservation)
        .where(Reservation.user_id == user.id, Reservation.status == "reserved")
    )
    if int(open_count or 0) >= settings.MAX_OPEN_RESERVATIONS:
        raise AppError("too_many_open", "Imate previše otvorenih rezervacija.", 409)

    # Rule 8: enough bags left.
    if offer.quantity_reserved + quantity > offer.quantity_total:
        raise AppError("bags_gone", "Nema dovoljno kesica.", 409)

    taken = set(
        await session.scalars(
            select(Reservation.pickup_code).where(Reservation.offer_id == offer.id)
        )
    )
    reservation = Reservation(
        offer_id=offer.id,
        user_id=user.id,
        quantity=quantity,
        pickup_code=_new_pickup_code(taken),
        status="reserved",
        price_snapshot=offer.price,
    )
    session.add(reservation)
    offer.quantity_reserved += quantity  # rule 9
    await session.commit()
    return reservation


async def cancel(
    session: AsyncSession, user: User, reservation_id: uuid.UUID, clock: Clock
) -> Reservation:
    reservation = await session.get(Reservation, reservation_id)
    if reservation is None or reservation.user_id != user.id:
        raise AppError("reservation_not_found", "Rezervacija nije pronađena.", 404)
    if reservation.status != "reserved":
        raise AppError("cannot_cancel", "Ova rezervacija se ne može otkazati.", 409)

    offer = await session.scalar(
        select(Offer).where(Offer.id == reservation.offer_id).with_for_update()
    )
    if offer is None:
        raise AppError("offer_not_found", "Ponuda nije pronađena.", 404)

    # Rule 10: only until CANCEL_CUTOFF before pickup starts.
    if clock.now() > offer.pickup_start - _cancel_cutoff():
        raise AppError("cannot_cancel", "Ova rezervacija se ne može otkazati.", 409)

    reservation.status = "cancelled_by_user"
    reservation.cancelled_at = clock.now()
    offer.quantity_reserved -= reservation.quantity  # rule 9: bags go back
    await session.commit()
    return reservation


async def list_mine(session: AsyncSession, user: User) -> list[tuple[Reservation, Offer, Store]]:
    """The user's reservations, newest first, each with its offer and store."""
    rows = await session.execute(
        select(Reservation, Offer, Store)
        .join(Offer, Offer.id == Reservation.offer_id)
        .join(Store, Store.id == Offer.store_id)
        .where(Reservation.user_id == user.id)
        .order_by(Reservation.created_at.desc())
    )
    return [tuple(row) for row in rows.all()]


async def get_mine(
    session: AsyncSession, user: User, reservation_id: uuid.UUID
) -> tuple[Reservation, Offer, Store]:
    row = (
        await session.execute(
            select(Reservation, Offer, Store)
            .join(Offer, Offer.id == Reservation.offer_id)
            .join(Store, Store.id == Offer.store_id)
            .where(Reservation.id == reservation_id, Reservation.user_id == user.id)
        )
    ).first()
    if row is None:
        raise AppError("reservation_not_found", "Rezervacija nije pronađena.", 404)
    return tuple(row)
