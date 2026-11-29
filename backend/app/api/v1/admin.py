"""Admin API: login/logout and CRUD for partners, stores and partner staff (M3)."""

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import clear_auth_cookies, require_admin, set_auth_cookies
from app.core.clock import RealClock
from app.core.security import AUD_ADMIN
from app.db import get_session
from app.models import Admin
from app.schemas.admin import (
    AdminDashboardRead,
    AdminLoginRequest,
    AdminRead,
    BlockRequest,
    StatementRow,
    UserAdminRead,
)
from app.schemas.partner import (
    PartnerCreate,
    PartnerRead,
    PartnerUpdate,
    StaffCreate,
    StaffRead,
    StaffUpdate,
    StoreCreate,
    StoreRead,
    StoreUpdate,
)
from app.services import auth, blocks, partners, statements

router = APIRouter(prefix="/admin", tags=["admin"])


# --- Auth ---


@router.post("/auth/login", response_model=AdminRead)
async def login(
    body: AdminLoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> Admin:
    admin = await auth.authenticate_admin(session, body.email, body.password, RealClock())
    set_auth_cookies(response, str(admin.id), AUD_ADMIN)
    return admin


@router.post("/auth/logout")
async def logout(response: Response, _: Admin = Depends(require_admin)) -> dict[str, str]:
    clear_auth_cookies(response)
    return {"status": "ok"}


@router.get("/me", response_model=AdminRead)
async def me(admin: Admin = Depends(require_admin)) -> Admin:
    return admin


# --- Partners ---


@router.get("/partners", response_model=list[PartnerRead])
async def list_partners(
    _: Admin = Depends(require_admin), session: AsyncSession = Depends(get_session)
):
    return await partners.list_partners(session)


@router.post("/partners", response_model=PartnerRead, status_code=201)
async def create_partner(
    body: PartnerCreate,
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await partners.create_partner(session, body, RealClock())


@router.get("/partners/{partner_id}", response_model=PartnerRead)
async def get_partner(
    partner_id: uuid.UUID,
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await partners.get_partner(session, partner_id)


@router.patch("/partners/{partner_id}", response_model=PartnerRead)
async def update_partner(
    partner_id: uuid.UUID,
    body: PartnerUpdate,
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await partners.update_partner(session, partner_id, body)


# --- Stores ---


@router.get("/stores", response_model=list[StoreRead])
async def list_stores(
    partner_id: uuid.UUID | None = None,
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await partners.list_stores(session, partner_id)


@router.post("/stores", response_model=StoreRead, status_code=201)
async def create_store(
    body: StoreCreate,
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await partners.create_store(session, body)


@router.get("/stores/{store_id}", response_model=StoreRead)
async def get_store(
    store_id: uuid.UUID,
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await partners.get_store(session, store_id)


@router.patch("/stores/{store_id}", response_model=StoreRead)
async def update_store(
    store_id: uuid.UUID,
    body: StoreUpdate,
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await partners.update_store(session, store_id, body)


# --- Partner staff ---


@router.get("/staff", response_model=list[StaffRead])
async def list_staff(
    partner_id: uuid.UUID | None = None,
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await partners.list_staff(session, partner_id)


@router.post("/staff", response_model=StaffRead, status_code=201)
async def create_staff(
    body: StaffCreate,
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await partners.create_staff(session, body)


@router.patch("/staff/{staff_id}", response_model=StaffRead)
async def update_staff(
    staff_id: uuid.UUID,
    body: StaffUpdate,
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await partners.update_staff(session, staff_id, body)


# --- Users and blocks (M6, rule 17) ---


@router.get("/users", response_model=list[UserAdminRead])
async def list_users(
    _: Admin = Depends(require_admin), session: AsyncSession = Depends(get_session)
):
    return await blocks.list_users(session)


@router.post("/users/{user_id}/block", response_model=UserAdminRead)
async def block_user(
    user_id: uuid.UUID,
    body: BlockRequest,
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    user = await blocks.get_user(session, user_id)
    return await blocks.admin_block(session, user, RealClock(), body.reason)


@router.post("/users/{user_id}/unblock", response_model=UserAdminRead)
async def unblock_user(
    user_id: uuid.UUID,
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    user = await blocks.get_user(session, user_id)
    return await blocks.admin_unblock(session, user)


# --- Numbers and statements (M7) ---


@router.get("/dashboard", response_model=AdminDashboardRead)
async def dashboard(
    _: Admin = Depends(require_admin), session: AsyncSession = Depends(get_session)
):
    return await statements.admin_dashboard(session, RealClock())


@router.get("/statements", response_model=list[StatementRow])
async def monthly_statements(
    month: str = Query(..., pattern=r"^\d{4}-\d{2}$"),
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    return await statements.admin_statements(session, month)


@router.get("/statements.csv")
async def statements_csv(
    month: str = Query(..., pattern=r"^\d{4}-\d{2}$"),
    _: Admin = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> Response:
    rows = await statements.admin_statements(session, month)
    return Response(
        content=statements.statements_csv(rows),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="statements-{month}.csv"'},
    )
