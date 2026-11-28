"""Unique-constraint tests from BRIEF section 5 (M2 "Done when")."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Offer, Partner, Rating, Reservation, Store, User

A_DAY = date(2026, 11, 29)


async def _partner(session: AsyncSession) -> Partner:
    p = Partner(
        name=f"P-{uuid.uuid4().hex[:8]}",
        contact_name="Kontakt",
        contact_phone="+38733000000",
        contact_email="c@example.com",
        free_until=date(2026, 1, 1),
    )
    session.add(p)
    await session.flush()
    return p


async def _store(session: AsyncSession, partner: Partner) -> Store:
    s = Store(
        partner_id=partner.id,
        name=f"S-{uuid.uuid4().hex[:8]}",
        address="Adresa 1",
        municipality="Centar",
        lat=43.85,
        lng=18.42,
        category="bakery",
    )
    session.add(s)
    await session.flush()
    return s


def _make_offer(store_id: uuid.UUID, day: date) -> Offer:
    now = datetime.now(UTC)
    return Offer(
        store_id=store_id,
        date=day,
        quantity_total=5,
        price=400,
        original_value=1200,
        pickup_start=now,
        pickup_end=now + timedelta(hours=1),
        bag_description="Mix",
    )


async def _user(session: AsyncSession) -> User:
    u = User(phone=f"+387{uuid.uuid4().int % 10**9:09d}", name="U")
    session.add(u)
    await session.flush()
    return u


def _make_reservation(offer_id: uuid.UUID, user_id: uuid.UUID, code: str = "ABCDE") -> Reservation:
    return Reservation(
        offer_id=offer_id,
        user_id=user_id,
        quantity=1,
        pickup_code=code,
        price_snapshot=400,
    )


async def test_one_offer_per_store_per_day(session: AsyncSession) -> None:
    store = await _store(session, await _partner(session))
    session.add(_make_offer(store.id, A_DAY))
    await session.flush()

    session.add(_make_offer(store.id, A_DAY))  # duplicate (store_id, date)
    with pytest.raises(IntegrityError):
        await session.flush()


async def test_unique_pickup_code_per_offer(session: AsyncSession) -> None:
    store = await _store(session, await _partner(session))
    offer = _make_offer(store.id, A_DAY)
    session.add(offer)
    user_a = await _user(session)
    user_b = await _user(session)
    await session.flush()

    session.add(_make_reservation(offer.id, user_a.id))
    await session.flush()

    session.add(_make_reservation(offer.id, user_b.id))  # same code, same offer
    with pytest.raises(IntegrityError):
        await session.flush()


async def test_one_rating_per_reservation(session: AsyncSession) -> None:
    store = await _store(session, await _partner(session))
    offer = _make_offer(store.id, A_DAY)
    session.add(offer)
    user = await _user(session)
    await session.flush()

    reservation = _make_reservation(offer.id, user.id)
    session.add(reservation)
    await session.flush()

    session.add(Rating(reservation_id=reservation.id, stars=5))
    await session.flush()

    session.add(Rating(reservation_id=reservation.id, stars=4))  # duplicate reservation_id
    with pytest.raises(IntegrityError):
        await session.flush()
