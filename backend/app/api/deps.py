"""Shared API dependencies: auth cookies and role guards."""

import uuid

from fastapi import Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import AppError
from app.core.security import (
    AUD_ADMIN,
    AUD_PARTNER,
    AUD_USER,
    TokenError,
    create_token,
    decode_token,
)
from app.db import get_session
from app.models import Admin, PartnerStaff, User

ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"


def set_auth_cookies(response: Response, subject: str, audience: str) -> None:
    access_ttl = settings.ACCESS_TOKEN_TTL_MINUTES * 60
    refresh_ttl = settings.REFRESH_TOKEN_TTL_DAYS * 86400
    opts = {"httponly": True, "secure": settings.COOKIE_SECURE, "samesite": "lax", "path": "/"}
    response.set_cookie(
        ACCESS_COOKIE, create_token(subject, audience, access_ttl), max_age=access_ttl, **opts
    )
    response.set_cookie(
        REFRESH_COOKIE, create_token(subject, audience, refresh_ttl), max_age=refresh_ttl, **opts
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/")


def _unauthenticated() -> AppError:
    return AppError("not_authenticated", "Prijava je potrebna.", 401)


async def require_admin(request: Request, session: AsyncSession = Depends(get_session)) -> Admin:
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise _unauthenticated()
    try:
        payload = decode_token(token, AUD_ADMIN)
        admin_id = uuid.UUID(payload["sub"])
    except (TokenError, KeyError, ValueError) as exc:
        raise _unauthenticated() from exc
    admin = await session.get(Admin, admin_id)
    if admin is None:
        raise _unauthenticated()
    return admin


async def require_staff(
    request: Request, session: AsyncSession = Depends(get_session)
) -> PartnerStaff:
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise _unauthenticated()
    try:
        payload = decode_token(token, AUD_PARTNER)
        staff_id = uuid.UUID(payload["sub"])
    except (TokenError, KeyError, ValueError) as exc:
        raise _unauthenticated() from exc
    staff = await session.get(PartnerStaff, staff_id)
    if staff is None or not staff.active:
        raise _unauthenticated()
    return staff


async def require_user(request: Request, session: AsyncSession = Depends(get_session)) -> User:
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise _unauthenticated()
    try:
        payload = decode_token(token, AUD_USER)
        user_id = uuid.UUID(payload["sub"])
    except (TokenError, KeyError, ValueError) as exc:
        raise _unauthenticated() from exc
    user = await session.get(User, user_id)
    if user is None or user.deleted_at is not None:
        raise _unauthenticated()
    return user
