"""Customer API (M5): phone OTP login, browse offers, reserve, cancel.

Ratings and account deletion are M8; pickup is M6. Browsing offers is public;
everything tied to an account requires the user cookie.
"""

import uuid

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    REFRESH_COOKIE,
    clear_auth_cookies,
    require_user,
    set_auth_cookies,
)
from app.core.clock import RealClock
from app.core.errors import AppError
from app.core.security import AUD_USER, TokenError, decode_token
from app.db import get_session
from app.models import Offer, Rating, Reservation, Store, User
from app.schemas.user import (
    OfferListItem,
    OfferSummary,
    OtpRequest,
    OtpVerify,
    RatingCreate,
    RatingRead,
    ReservationRead,
    ReserveRequest,
    StoreSummary,
    UserMeRead,
    UserMeUpdate,
)
from app.services import accounts, offers, otp, ratings, reservations
from app.sms import get_sms_provider

router = APIRouter(tags=["user"])


def _offer_item(offer: Offer, store: Store, distance_km: float | None) -> OfferListItem:
    return OfferListItem(
        offer=OfferSummary.model_validate(offer),
        store=StoreSummary.model_validate(store),
        bags_left=offer.quantity_total - offer.quantity_reserved,
        distance_km=distance_km,
    )


def _reservation_read(
    reservation: Reservation, offer: Offer, store: Store, rating: Rating | None = None
) -> ReservationRead:
    clock = RealClock()
    return ReservationRead(
        id=reservation.id,
        status=reservation.status,
        quantity=reservation.quantity,
        pickup_code=reservation.pickup_code,
        price_snapshot=reservation.price_snapshot,
        created_at=reservation.created_at,
        cancelled_at=reservation.cancelled_at,
        can_cancel=reservations.can_cancel(reservation, offer, clock),
        can_rate=ratings.can_rate(reservation, rating, clock),
        rating=RatingRead.model_validate(rating) if rating is not None else None,
        offer=OfferSummary.model_validate(offer),
        store=StoreSummary.model_validate(store),
    )


# --- Auth ---


@router.post("/auth/otp/request")
async def otp_request(
    body: OtpRequest, request: Request, session: AsyncSession = Depends(get_session)
) -> dict[str, str]:
    ip = request.client.host if request.client else "unknown"
    await otp.request_otp(session, body.phone, ip, RealClock(), get_sms_provider())
    return {"status": "ok"}


@router.post("/auth/otp/verify", response_model=UserMeRead)
async def otp_verify(
    body: OtpVerify, response: Response, session: AsyncSession = Depends(get_session)
) -> User:
    user = await otp.verify_otp(session, body.phone, body.code, RealClock())
    set_auth_cookies(response, str(user.id), AUD_USER)
    return user


@router.post("/auth/refresh", response_model=UserMeRead)
async def refresh(
    request: Request, response: Response, session: AsyncSession = Depends(get_session)
) -> User:
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise AppError("not_authenticated", "Prijava je potrebna.", 401)
    try:
        payload = decode_token(token, AUD_USER)
        user_id = uuid.UUID(payload["sub"])
    except (TokenError, KeyError, ValueError) as exc:
        raise AppError("not_authenticated", "Prijava je potrebna.", 401) from exc
    user = await session.get(User, user_id)
    if user is None or user.deleted_at is not None:
        raise AppError("not_authenticated", "Prijava je potrebna.", 401)
    set_auth_cookies(response, str(user.id), AUD_USER)
    return user


@router.post("/auth/logout")
async def logout(response: Response, _: User = Depends(require_user)) -> dict[str, str]:
    clear_auth_cookies(response)
    return {"status": "ok"}


# --- Account ---


@router.get("/me", response_model=UserMeRead)
async def me(user: User = Depends(require_user)) -> User:
    return user


@router.patch("/me", response_model=UserMeRead)
async def update_me(
    body: UserMeUpdate,
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> User:
    if body.name is not None:
        user.name = body.name
        await session.commit()
    return user


@router.delete("/me", status_code=204)
async def delete_me(
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    await accounts.delete_me(session, user, RealClock())  # rule 21
    response = Response(status_code=204)
    clear_auth_cookies(response)  # end the session
    return response


# --- Offers (public) ---


@router.get("/offers", response_model=list[OfferListItem])
async def list_offers(
    lat: float | None = Query(None),
    lng: float | None = Query(None),
    radius_km: float | None = Query(None),
    category: str | None = Query(None),
    session: AsyncSession = Depends(get_session),
) -> list[OfferListItem]:
    rows = await offers.list_offers(session, RealClock(), lat, lng, radius_km, category)
    return [_offer_item(offer, store, distance) for offer, store, distance in rows]


@router.get("/offers/{offer_id}", response_model=OfferListItem)
async def get_offer(
    offer_id: uuid.UUID, session: AsyncSession = Depends(get_session)
) -> OfferListItem:
    offer, store = await offers.get_offer_detail(session, offer_id)
    return _offer_item(offer, store, None)


# --- Reservations ---


@router.post("/offers/{offer_id}/reservations", response_model=ReservationRead, status_code=201)
async def create_reservation(
    offer_id: uuid.UUID,
    body: ReserveRequest,
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> ReservationRead:
    reservation = await reservations.reserve(session, user, offer_id, body.quantity, RealClock())
    reservation, offer, store = await reservations.get_mine(session, user, reservation.id)
    return _reservation_read(reservation, offer, store)


@router.get("/reservations", response_model=list[ReservationRead])
async def list_reservations(
    user: User = Depends(require_user), session: AsyncSession = Depends(get_session)
) -> list[ReservationRead]:
    rows = await reservations.list_mine(session, user)
    rating_map = await ratings.map_for_user(session, user)
    return [_reservation_read(r, offer, store, rating_map.get(r.id)) for r, offer, store in rows]


@router.post("/reservations/{reservation_id}/rating", response_model=ReservationRead)
async def rate_reservation(
    reservation_id: uuid.UUID,
    body: RatingCreate,
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> ReservationRead:
    await ratings.rate(session, user, reservation_id, body.stars, body.comment, RealClock())
    reservation, offer, store = await reservations.get_mine(session, user, reservation_id)
    rating = await ratings.get_for_reservation(session, reservation_id)
    return _reservation_read(reservation, offer, store, rating)


@router.post("/reservations/{reservation_id}/cancel", response_model=ReservationRead)
async def cancel_reservation(
    reservation_id: uuid.UUID,
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> ReservationRead:
    await reservations.cancel(session, user, reservation_id, RealClock())
    reservation, offer, store = await reservations.get_mine(session, user, reservation_id)
    return _reservation_read(reservation, offer, store)
