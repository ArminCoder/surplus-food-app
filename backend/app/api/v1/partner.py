"""Partner panel API (M4): staff login, weekly plan, today's offer edits.

Reservations list, pickup, no-show and undo are added in M5/M6. Every store/offer
route is scoped to the staff member's own partner.
"""

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import clear_auth_cookies, require_staff, set_auth_cookies
from app.core.clock import RealClock
from app.core.security import AUD_PARTNER
from app.db import get_session
from app.models import PartnerStaff
from app.schemas.partner import (
    OfferQuantityUpdate,
    OfferRead,
    ReservationRead,
    StaffLoginRequest,
    StaffMeRead,
    StoreRead,
    TodayRead,
    WeeklyPlanPut,
    WeeklyPlanRead,
)
from app.services import auth, offers, partners
from app.sms import get_sms_provider

router = APIRouter(prefix="/partner", tags=["partner"])


# --- Auth ---


@router.post("/auth/login", response_model=StaffMeRead)
async def login(
    body: StaffLoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> PartnerStaff:
    staff = await auth.authenticate_staff(session, body.email, body.password, RealClock())
    set_auth_cookies(response, str(staff.id), AUD_PARTNER)
    return staff


@router.post("/auth/logout")
async def logout(response: Response, _: PartnerStaff = Depends(require_staff)) -> dict[str, str]:
    clear_auth_cookies(response)
    return {"status": "ok"}


@router.get("/me", response_model=StaffMeRead)
async def me(staff: PartnerStaff = Depends(require_staff)) -> PartnerStaff:
    return staff


# --- Stores ---


@router.get("/stores", response_model=list[StoreRead])
async def list_stores(
    staff: PartnerStaff = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
):
    return await partners.list_stores(session, staff.partner_id)


# --- Weekly plan ---


@router.get("/stores/{store_id}/weekly-plan", response_model=list[WeeklyPlanRead])
async def get_weekly_plan(
    store_id: uuid.UUID,
    staff: PartnerStaff = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
):
    store = await partners.get_store_for_staff(session, store_id, staff)
    return await offers.get_weekly_plan(session, store)


@router.put("/stores/{store_id}/weekly-plan", response_model=list[WeeklyPlanRead])
async def put_weekly_plan(
    store_id: uuid.UUID,
    body: WeeklyPlanPut,
    staff: PartnerStaff = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
):
    store = await partners.get_store_for_staff(session, store_id, staff)
    return await offers.put_weekly_plan(session, store, body.rows)


# --- Today's offer ---


@router.get("/stores/{store_id}/today", response_model=TodayRead)
async def get_today(
    store_id: uuid.UUID,
    staff: PartnerStaff = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> TodayRead:
    store = await partners.get_store_for_staff(session, store_id, staff)
    offer, reservations = await offers.get_today(session, store, RealClock())
    return TodayRead(
        offer=OfferRead.model_validate(offer) if offer is not None else None,
        reservations=[
            ReservationRead(
                id=r.id,
                name=name,
                quantity=r.quantity,
                pickup_code=r.pickup_code,
                status=r.status,
                created_at=r.created_at,
            )
            for r, name in reservations
        ],
    )


@router.patch("/offers/{offer_id}", response_model=OfferRead)
async def update_offer_quantity(
    offer_id: uuid.UUID,
    body: OfferQuantityUpdate,
    staff: PartnerStaff = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
):
    offer = await offers.get_offer_for_staff(session, offer_id, staff)
    return await offers.set_offer_quantity(session, offer, body.quantity)


@router.post("/offers/{offer_id}/cancel", response_model=OfferRead)
async def cancel_offer(
    offer_id: uuid.UUID,
    staff: PartnerStaff = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
):
    offer = await offers.get_offer_for_staff(session, offer_id, staff)
    return await offers.cancel_offer_today(session, offer, get_sms_provider(), RealClock())
