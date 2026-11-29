"""Pickup, no-show and undo for the partner panel (BRIEF rules 13, 14).

Pickup saves the fee snapshot; undo is allowed until midnight of the offer's day.
None of these change ``quantity_reserved`` — rule 9 counts reserved + picked_up +
no_show alike, so only reserve/cancel move it. Time comes from the Clock.
"""

import uuid
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import settings
from app.core.errors import AppError
from app.models import Offer, Partner, Reservation, Store, User
from app.services import blocks

TZ = ZoneInfo(settings.TIMEZONE)


def _local_today(clock: Clock):
    return clock.now().astimezone(TZ).date()


def _fee(offer: Offer, partner: Partner, quantity: int, clock: Clock) -> int:
    """0 inside the free period, else fee_per_bag × quantity (BRIEF rule 13)."""
    if _local_today(clock) <= partner.free_until:
        return 0
    return partner.fee_per_bag * quantity


def can_undo(offer: Offer, clock: Clock) -> bool:
    """Undo is allowed until midnight of the offer's day (rule 14)."""
    return _local_today(clock) == offer.date


async def _offer_and_partner(
    session: AsyncSession, reservation: Reservation
) -> tuple[Offer, Partner]:
    row = (
        await session.execute(
            select(Offer, Partner)
            .join(Store, Store.id == Offer.store_id)
            .join(Partner, Partner.id == Store.partner_id)
            .where(Offer.id == reservation.offer_id)
        )
    ).first()
    offer, partner = row
    return offer, partner


async def pickup(session: AsyncSession, reservation: Reservation, clock: Clock) -> Reservation:
    if reservation.status != "reserved":
        raise AppError("cannot_pickup", "Preuzimanje nije moguće.", 409)
    offer, partner = await _offer_and_partner(session, reservation)
    reservation.status = "picked_up"
    reservation.picked_up_at = clock.now()
    reservation.fee_snapshot = _fee(offer, partner, reservation.quantity, clock)
    await session.commit()
    return reservation


async def pickup_by_code(
    session: AsyncSession, store: Store, code: str, clock: Clock
) -> Reservation:
    reservation = await session.scalar(
        select(Reservation)
        .join(Offer, Offer.id == Reservation.offer_id)
        .where(
            Offer.store_id == store.id,
            Offer.date == _local_today(clock),
            Reservation.pickup_code == code.strip().upper(),
            Reservation.status == "reserved",
        )
    )
    if reservation is None:
        raise AppError("code_not_found", "Kod nije pronađen ili je već iskorišten.", 404)
    return await pickup(session, reservation, clock)


async def mark_no_show(
    session: AsyncSession, reservation: Reservation, clock: Clock
) -> Reservation:
    if reservation.status != "reserved":
        raise AppError("cannot_no_show", "Označavanje nije moguće.", 409)
    reservation.status = "no_show"
    user = await session.get(User, reservation.user_id)
    if user is not None:
        await blocks.apply_auto_block_if_needed(session, user, clock)  # rule 16
    await session.commit()
    return reservation


async def undo(session: AsyncSession, reservation: Reservation, clock: Clock) -> Reservation:
    if reservation.status not in ("picked_up", "no_show"):
        raise AppError("cannot_undo", "Nema šta poništiti.", 409)
    offer = await session.get(Offer, reservation.offer_id)
    if not can_undo(offer, clock):
        raise AppError("too_late_to_undo", "Poništavanje više nije moguće.", 409)

    was_no_show = reservation.status == "no_show"
    reservation.status = "reserved"
    reservation.picked_up_at = None
    reservation.fee_snapshot = None
    if was_no_show:
        user = await session.get(User, reservation.user_id)
        if user is not None:
            await blocks.maybe_lift_auto_block(session, user, clock)  # rule 14
    await session.commit()
    return reservation


async def get_reservation_for_staff(
    session: AsyncSession, reservation_id: uuid.UUID, partner_id: uuid.UUID
) -> Reservation:
    """A reservation only when it belongs to the staff member's partner, else 404."""
    row = (
        await session.execute(
            select(Reservation, Store.partner_id)
            .join(Offer, Offer.id == Reservation.offer_id)
            .join(Store, Store.id == Offer.store_id)
            .where(Reservation.id == reservation_id)
        )
    ).first()
    if row is None or row[1] != partner_id:
        raise AppError("reservation_not_found", "Rezervacija nije pronađena.", 404)
    return row[0]
