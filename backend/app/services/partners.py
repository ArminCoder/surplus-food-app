"""CRUD for partners, stores and partner staff (admin side, M3)."""

import uuid
from datetime import timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import settings
from app.core.errors import AppError
from app.core.security import hash_password
from app.models import Partner, PartnerStaff, Store
from app.schemas.partner import (
    PartnerCreate,
    PartnerUpdate,
    StaffCreate,
    StaffUpdate,
    StoreCreate,
    StoreUpdate,
)

TZ = ZoneInfo(settings.TIMEZONE)

_STORE_NOT_FOUND = AppError("store_not_found", "Objekat nije pronađen.", 404)


def _enum_value(value):
    return value.value if hasattr(value, "value") else value


# --- Partners ---


async def list_partners(session: AsyncSession) -> list[Partner]:
    return list(await session.scalars(select(Partner).order_by(Partner.name)))


async def get_partner(session: AsyncSession, partner_id: uuid.UUID) -> Partner:
    partner = await session.get(Partner, partner_id)
    if partner is None:
        raise AppError("partner_not_found", "Partner nije pronađen.", 404)
    return partner


async def create_partner(session: AsyncSession, data: PartnerCreate, clock: Clock) -> Partner:
    free_until = data.free_until or (
        clock.now().astimezone(TZ).date() + timedelta(days=settings.DEFAULT_FREE_PERIOD_DAYS)
    )
    partner = Partner(
        name=data.name,
        legal_name=data.legal_name,
        contact_name=data.contact_name,
        contact_phone=data.contact_phone,
        contact_email=data.contact_email,
        fee_per_bag=data.fee_per_bag,
        free_until=free_until,
        active=data.active,
    )
    session.add(partner)
    await session.commit()
    return partner


async def update_partner(
    session: AsyncSession, partner_id: uuid.UUID, data: PartnerUpdate
) -> Partner:
    partner = await get_partner(session, partner_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(partner, field, value)
    await session.commit()
    return partner


# --- Stores ---


async def list_stores(session: AsyncSession, partner_id: uuid.UUID | None = None) -> list[Store]:
    stmt = select(Store).order_by(Store.name)
    if partner_id is not None:
        stmt = stmt.where(Store.partner_id == partner_id)
    return list(await session.scalars(stmt))


async def get_store(session: AsyncSession, store_id: uuid.UUID) -> Store:
    store = await session.get(Store, store_id)
    if store is None:
        raise _STORE_NOT_FOUND
    return store


async def get_store_for_staff(
    session: AsyncSession, store_id: uuid.UUID, staff: PartnerStaff
) -> Store:
    """A store only belongs to the staff member's own partner, else 404.

    Returning 404 (not 403) means staff of partner A cannot even tell that a store
    of partner B exists (BRIEF rule, M3/M4 isolation).
    """
    store = await session.get(Store, store_id)
    if store is None or store.partner_id != staff.partner_id:
        raise _STORE_NOT_FOUND
    return store


async def create_store(session: AsyncSession, data: StoreCreate) -> Store:
    await get_partner(session, data.partner_id)  # 404 if the partner is unknown
    store = Store(
        partner_id=data.partner_id,
        name=data.name,
        address=data.address,
        municipality=data.municipality,
        lat=data.lat,
        lng=data.lng,
        category=data.category.value,
        photo_url=data.photo_url,
        description=data.description,
        active=data.active,
    )
    session.add(store)
    await session.commit()
    return store


async def update_store(session: AsyncSession, store_id: uuid.UUID, data: StoreUpdate) -> Store:
    store = await get_store(session, store_id)
    payload = data.model_dump(exclude_unset=True)
    if payload.get("category") is not None:
        payload["category"] = _enum_value(payload["category"])
    for field, value in payload.items():
        setattr(store, field, value)
    await session.commit()
    return store


# --- Partner staff ---


async def list_staff(
    session: AsyncSession, partner_id: uuid.UUID | None = None
) -> list[PartnerStaff]:
    stmt = select(PartnerStaff).order_by(PartnerStaff.email)
    if partner_id is not None:
        stmt = stmt.where(PartnerStaff.partner_id == partner_id)
    return list(await session.scalars(stmt))


async def create_staff(session: AsyncSession, data: StaffCreate) -> PartnerStaff:
    await get_partner(session, data.partner_id)
    staff = PartnerStaff(
        partner_id=data.partner_id,
        email=data.email.strip().lower(),
        password_hash=hash_password(data.password),
        name=data.name,
        active=data.active,
    )
    session.add(staff)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError("email_taken", "Email je već zauzet.", 409) from exc
    return staff


async def update_staff(
    session: AsyncSession, staff_id: uuid.UUID, data: StaffUpdate
) -> PartnerStaff:
    staff = await session.get(PartnerStaff, staff_id)
    if staff is None:
        raise AppError("staff_not_found", "Nalog nije pronađen.", 404)
    if data.name is not None:
        staff.name = data.name
    if data.active is not None:
        staff.active = data.active
    if data.password is not None:
        staff.password_hash = hash_password(data.password)
    await session.commit()
    return staff
