"""Numbers and statements (BRIEF M7).

Read-only aggregation over offers and reservations. The fee was snapshotted at
pickup (rule 13), so statements just sum ``fee_snapshot`` over ``picked_up``.
Counts are in bags (sum of ``quantity``). Time comes from the Clock.
"""

import csv
import io
import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import settings
from app.core.errors import AppError
from app.models import Offer, Partner, Reservation, Store

TZ = ZoneInfo(settings.TIMEZONE)

# Bags taken off the shelf (BRIEF: "sold").
SOLD_STATES = ("reserved", "picked_up", "no_show")


def _local_date(clock: Clock) -> date:
    return clock.now().astimezone(TZ).date()


def month_range(month: str) -> tuple[date, date]:
    """Parse 'YYYY-MM' into [first_of_month, first_of_next_month)."""
    try:
        start = datetime.strptime(month, "%Y-%m").date().replace(day=1)
    except ValueError as exc:
        raise AppError("invalid_month", "Mjesec mora biti u obliku YYYY-MM.", 422) from exc
    end = date(start.year + 1, 1, 1) if start.month == 12 else date(start.year, start.month + 1, 1)
    return start, end


def _km(feninga: int) -> str:
    return f"{feninga // 100},{feninga % 100:02d}"


def _picked(expr):
    return func.coalesce(func.sum(case((Reservation.status == "picked_up", expr), else_=0)), 0)


async def partner_stats(session: AsyncSession, partner_id: uuid.UUID, month: str) -> dict[str, int]:
    start, end = month_range(month)

    offered = await session.scalar(
        select(func.coalesce(func.sum(Offer.quantity_total), 0))
        .select_from(Offer)
        .join(Store, Store.id == Offer.store_id)
        .where(Store.partner_id == partner_id, Offer.date >= start, Offer.date < end)
    )

    row = (
        await session.execute(
            select(
                func.coalesce(
                    func.sum(
                        case((Reservation.status.in_(SOLD_STATES), Reservation.quantity), else_=0)
                    ),
                    0,
                ),
                _picked(Reservation.quantity),
                func.coalesce(
                    func.sum(
                        case((Reservation.status == "no_show", Reservation.quantity), else_=0)
                    ),
                    0,
                ),
                _picked(Reservation.price_snapshot * Reservation.quantity),
                _picked(Reservation.fee_snapshot),
            )
            .select_from(Reservation)
            .join(Offer, Offer.id == Reservation.offer_id)
            .join(Store, Store.id == Offer.store_id)
            .where(Store.partner_id == partner_id, Offer.date >= start, Offer.date < end)
        )
    ).one()

    sold, picked_up, no_show, money_earned, fee = row
    return {
        "bags_offered": int(offered or 0),
        "bags_sold": int(sold),
        "bags_picked_up": int(picked_up),
        "bags_no_show": int(no_show),
        "money_earned": int(money_earned),
        "fee": int(fee),
    }


async def admin_statements(session: AsyncSession, month: str) -> list[dict]:
    """Per active partner: bags picked up and fee total for the month (rule M7)."""
    start, end = month_range(month)
    rows = await session.execute(
        select(
            Partner.id,
            Partner.name,
            _picked(Reservation.quantity),
            _picked(Reservation.fee_snapshot),
        )
        .select_from(Partner)
        .join(Store, Store.partner_id == Partner.id, isouter=True)
        .join(
            Offer,
            and_(Offer.store_id == Store.id, Offer.date >= start, Offer.date < end),
            isouter=True,
        )
        .join(Reservation, Reservation.offer_id == Offer.id, isouter=True)
        .where(Partner.active.is_(True))
        .group_by(Partner.id, Partner.name)
        .order_by(Partner.name)
    )
    return [
        {
            "partner_id": pid,
            "partner_name": name,
            "bags_picked_up": int(bags),
            "fee_total": int(fee),
        }
        for pid, name, bags, fee in rows.all()
    ]


def statements_csv(rows: list[dict]) -> bytes:
    """UTF-8 with BOM, ';'-delimited so Excel shows č/ć/š/ž/đ and comma decimals."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["Partner", "Preuzeto (kesica)", "Naknada (KM)"])
    for row in rows:
        writer.writerow([row["partner_name"], row["bags_picked_up"], _km(row["fee_total"])])
    return b"\xef\xbb\xbf" + buffer.getvalue().encode("utf-8")


async def admin_dashboard(session: AsyncSession, clock: Clock) -> dict:
    today = _local_date(clock)

    active_offers = await session.scalar(
        select(func.count()).select_from(Offer).where(Offer.date == today, Offer.status == "active")
    )
    offered, reserved = (
        await session.execute(
            select(
                func.coalesce(func.sum(Offer.quantity_total), 0),
                func.coalesce(func.sum(Offer.quantity_reserved), 0),
            ).where(Offer.date == today)
        )
    ).one()

    picked_up, no_show = (
        await session.execute(
            select(_picked(Reservation.quantity), _no_show(Reservation.quantity))
            .select_from(Reservation)
            .join(Offer, Offer.id == Reservation.offer_id)
            .where(Offer.date == today)
        )
    ).one()

    denom = int(picked_up) + int(no_show)
    rate = round(int(no_show) / denom, 2) if denom else 0.0
    return {
        "active_offers": int(active_offers or 0),
        "bags_offered": int(offered),
        "bags_reserved": int(reserved),
        "bags_picked_up": int(picked_up),
        "bags_no_show": int(no_show),
        "no_show_rate": rate,
    }


def _no_show(expr):
    return func.coalesce(func.sum(case((Reservation.status == "no_show", expr), else_=0)), 0)
