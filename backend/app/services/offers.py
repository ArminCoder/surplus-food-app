"""Offer and weekly-plan rules for the partner panel (M4).

Covers BRIEF rules 1 (plan/offer validation), 2 (daily offer creation), 3 (plan
edits apply next day), 11 (lower today's quantity) and 12 (cancel today's offer).
All business rules live here; routers and the worker only call these functions.
Time always comes from the Clock, never ``datetime.now()`` (CLAUDE.md).
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, time
from datetime import date as date_cls
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import settings
from app.core.errors import AppError
from app.models import Offer, Partner, PartnerStaff, Reservation, Store, User, WeeklyPlan
from app.schemas.partner import WeeklyPlanRow
from app.sms.base import SmsProvider

TZ = ZoneInfo(settings.TIMEZONE)

_OFFER_NOT_FOUND = AppError("offer_not_found", "Ponuda nije pronađena.", 404)


def _local_date(clock: Clock):
    """Today's date in the business time zone (BRIEF section 4)."""
    return clock.now().astimezone(TZ).date()


def _local_to_utc(day: date_cls, local_time: time) -> datetime:
    """Combine a local date and local clock time into a tz-aware UTC timestamp."""
    return datetime.combine(day, local_time, tzinfo=TZ).astimezone(UTC)


# --- Weekly plan (rules 1, 3) ---


async def get_weekly_plan(session: AsyncSession, store: Store) -> list[WeeklyPlan]:
    return list(
        await session.scalars(
            select(WeeklyPlan).where(WeeklyPlan.store_id == store.id).order_by(WeeklyPlan.weekday)
        )
    )


def _validate_row(row: WeeklyPlanRow) -> None:
    if row.quantity < 1:
        raise AppError("invalid_plan", "Količina mora biti najmanje 1.", 422)
    if row.price >= row.original_value:
        raise AppError("invalid_plan", "Cijena mora biti niža od originalne vrijednosti.", 422)
    if row.pickup_end <= row.pickup_start:
        raise AppError("invalid_plan", "Kraj preuzimanja mora biti nakon početka.", 422)


async def put_weekly_plan(
    session: AsyncSession, store: Store, rows: Sequence[WeeklyPlanRow]
) -> list[WeeklyPlan]:
    """Replace the store's weekly plan. Upsert by (store, weekday); drop weekdays not sent.

    A change applies from the next day only: today's offer, once created, is keyed on
    existence and never rewritten by this (BRIEF rule 3).
    """
    for row in rows:
        _validate_row(row)

    existing = {p.weekday: p for p in await get_weekly_plan(session, store)}
    seen: set[int] = set()
    for row in rows:
        seen.add(row.weekday)
        plan = existing.get(row.weekday)
        if plan is None:
            plan = WeeklyPlan(store_id=store.id, weekday=row.weekday)
            session.add(plan)
        plan.quantity = row.quantity
        plan.price = row.price
        plan.original_value = row.original_value
        plan.pickup_start = row.pickup_start
        plan.pickup_end = row.pickup_end
        plan.bag_description = row.bag_description
        plan.active = row.active

    for weekday, plan in existing.items():
        if weekday not in seen:
            await session.delete(plan)

    await session.commit()
    return await get_weekly_plan(session, store)


# --- Daily offer creation (rule 2) ---


async def create_daily_offers(session: AsyncSession, clock: Clock) -> int:
    """Create today's offers from active weekly plans. Returns how many were created.

    Idempotent: skips any store that already has an offer for today, so running it
    twice (05:00 cron and worker startup) creates each offer once (BRIEF rule 2).
    """
    today = _local_date(clock)
    weekday = today.weekday()

    rows = await session.execute(
        select(Store, WeeklyPlan)
        .join(Partner, Partner.id == Store.partner_id)
        .join(WeeklyPlan, WeeklyPlan.store_id == Store.id)
        .where(
            Partner.active.is_(True),
            Store.active.is_(True),
            WeeklyPlan.active.is_(True),
            WeeklyPlan.weekday == weekday,
        )
    )

    already = set(await session.scalars(select(Offer.store_id).where(Offer.date == today)))

    created = 0
    for store, plan in rows.all():
        if store.id in already:
            continue
        already.add(store.id)
        pickup_start = _local_to_utc(today, plan.pickup_start)
        pickup_end = _local_to_utc(today, plan.pickup_end)
        session.add(
            Offer(
                store_id=store.id,
                date=today,
                quantity_total=plan.quantity,
                quantity_reserved=0,
                price=plan.price,
                original_value=plan.original_value,
                pickup_start=pickup_start,
                pickup_end=pickup_end,
                bag_description=plan.bag_description,
                status="active",
            )
        )
        created += 1

    await session.commit()
    return created


# --- Today screen and offer edits (rules 11, 12) ---


async def get_offer_for_staff(
    session: AsyncSession, offer_id: uuid.UUID, staff: PartnerStaff
) -> Offer:
    offer = await session.get(Offer, offer_id)
    if offer is None:
        raise _OFFER_NOT_FOUND
    store = await session.get(Store, offer.store_id)
    if store is None or store.partner_id != staff.partner_id:
        raise _OFFER_NOT_FOUND
    return offer


async def get_today(
    session: AsyncSession, store: Store, clock: Clock
) -> tuple[Offer | None, list[Reservation]]:
    """Today's offer for the store (or None) plus its reservations (empty until M5)."""
    today = _local_date(clock)
    offer = await session.scalar(
        select(Offer).where(Offer.store_id == store.id, Offer.date == today)
    )
    if offer is None:
        return None, []
    reservations = list(
        await session.scalars(
            select(Reservation)
            .where(Reservation.offer_id == offer.id)
            .order_by(Reservation.created_at)
        )
    )
    return offer, reservations


async def set_offer_quantity(session: AsyncSession, offer: Offer, quantity: int) -> Offer:
    """Lower or raise today's bag count, but never below what is already reserved (rule 11)."""
    if quantity < 1:
        raise AppError("invalid_quantity", "Količina mora biti najmanje 1.", 422)
    if quantity < offer.quantity_reserved:
        raise AppError("below_reserved", "Količina ne može biti manja od broja rezervacija.", 422)
    offer.quantity_total = quantity
    await session.commit()
    return offer


async def cancel_offer_today(
    session: AsyncSession, offer: Offer, sms: SmsProvider, clock: Clock
) -> Offer:
    """Cancel today's offer. Open reservations become cancelled_by_partner and each
    user is texted. This does not count against the user (BRIEF rule 12)."""
    if offer.status != "active":
        raise AppError("offer_not_active", "Ponuda nije aktivna.", 409)

    offer.status = "cancelled"
    now = clock.now()
    message = f"{settings.APP_NAME}: Vaša rezervacija za danas je otkazana. Izvinjavamo se."

    open_reservations = await session.scalars(
        select(Reservation).where(
            Reservation.offer_id == offer.id, Reservation.status == "reserved"
        )
    )
    for reservation in open_reservations:
        reservation.status = "cancelled_by_partner"
        reservation.cancelled_at = now
        offer.quantity_reserved -= reservation.quantity
        user = await session.get(User, reservation.user_id)
        if user is not None and user.phone:
            sms.send(user.phone, message)

    await session.commit()
    return offer
