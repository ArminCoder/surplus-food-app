"""Command line tools.

    python -m app.cli create-admin --email you@example.com
    python -m app.cli seed

Both are safe to run more than once (idempotent by natural key).
"""

import argparse
import asyncio
import getpass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password
from app.db import async_session_factory
from app.models import (
    Admin,
    Offer,
    Partner,
    PartnerStaff,
    Store,
    User,
    WeeklyPlan,
)

TZ = ZoneInfo(settings.TIMEZONE)

# Demo credentials used by `seed` (dev only).
SEED_ADMIN_EMAIL = "admin@surplus.local"
SEED_ADMIN_PASSWORD = "admin12345"
SEED_STAFF_PASSWORD = "partner12345"


async def _get_or_create(session: AsyncSession, model, defaults=None, **keys):
    result = await session.execute(select(model).filter_by(**keys))
    obj = result.scalar_one_or_none()
    if obj is not None:
        return obj, False
    obj = model(**{**keys, **(defaults or {})})
    session.add(obj)
    await session.flush()
    return obj, True


# --- create-admin ---------------------------------------------------------


async def _create_admin(email: str) -> None:
    password = getpass.getpass("Password: ")
    confirm = getpass.getpass("Confirm password: ")
    if not password:
        raise SystemExit("Password must not be empty.")
    if password != confirm:
        raise SystemExit("Passwords do not match.")

    async with async_session_factory() as session:
        result = await session.execute(select(Admin).filter_by(email=email))
        admin = result.scalar_one_or_none()
        if admin is None:
            admin = Admin(email=email, password_hash=hash_password(password))
            session.add(admin)
            action = "created"
        else:
            admin.password_hash = hash_password(password)
            action = "updated"
        await session.commit()
    print(f"Admin {action}: {email}")


# --- seed -----------------------------------------------------------------

# Made-up shop names (never real businesses). Coordinates are plausible points in
# Centar and Novo Sarajevo. One partner's free period is already over.
SEED_PARTNERS = [
    {
        "name": "Pekara Zlatno Zrno",
        "free_past": False,
        "store": {
            "name": "Zlatno Zrno — Ferhadija",
            "address": "Ferhadija 15, Sarajevo",
            "municipality": "Centar",
            "lat": 43.8594,
            "lng": 18.4256,
            "category": "bakery",
            "bag": "Mix peciva",
        },
    },
    {
        "name": "Slastičarna Medeno Doba",
        "free_past": False,
        "store": {
            "name": "Medeno Doba — Titova",
            "address": "Maršala Tita 28, Sarajevo",
            "municipality": "Centar",
            "lat": 43.8605,
            "lng": 18.4178,
            "category": "pastry",
            "bag": "Kolači dana",
        },
    },
    {
        "name": "Restoran Stari Mlin",
        "free_past": False,
        "store": {
            "name": "Stari Mlin — Kolodvorska",
            "address": "Kolodvorska 11, Sarajevo",
            "municipality": "Novo Sarajevo",
            "lat": 43.8486,
            "lng": 18.3842,
            "category": "restaurant",
            "bag": "Topli obrok",
        },
    },
    {
        "name": "Market Svježe i Fino",
        "free_past": False,
        "store": {
            "name": "Svježe i Fino — Zmaja od Bosne",
            "address": "Zmaja od Bosne 4, Sarajevo",
            "municipality": "Novo Sarajevo",
            "lat": 43.8471,
            "lng": 18.3795,
            "category": "grocery",
            "bag": "Voće i povrće",
        },
    },
    {
        "name": "Hotel Vrbas Kutak",
        "free_past": False,
        "store": {
            "name": "Vrbas Kutak — Koševo",
            "address": "Koševo 20, Sarajevo",
            "municipality": "Centar",
            "lat": 43.8631,
            "lng": 18.4132,
            "category": "hotel",
            "bag": "Doručak paket",
        },
    },
    {
        "name": "Bistro Topli Kutak",
        "free_past": True,  # free period already over -> pickups show the fee
        "store": {
            "name": "Topli Kutak — Grbavica",
            "address": "Grbavička 8, Sarajevo",
            "municipality": "Novo Sarajevo",
            "lat": 43.8458,
            "lng": 18.3881,
            "category": "restaurant",
            "bag": "Iznenađenje kuhinje",
        },
    },
]

SEED_USERS = [
    {"phone": "+38761000001", "name": "Amar"},
    {"phone": "+38761000002", "name": "Lejla"},
    {"phone": "+38761000003", "name": "Tarik"},
]

PICKUP_START = time(18, 0)
PICKUP_END = time(21, 0)


def _slug(name: str) -> str:
    return "".join(c for c in name.lower() if c.isalnum())[:20]


def _local_dt(day: date, t: time) -> datetime:
    return datetime.combine(day, t, tzinfo=TZ)


async def _seed(session_factory=async_session_factory) -> dict:
    today = datetime.now(TZ).date()
    created = {"partners": 0, "stores": 0, "staff": 0, "plans": 0, "offers": 0, "users": 0}

    async with session_factory() as session:
        # Admin
        await _get_or_create(
            session,
            Admin,
            defaults={"password_hash": hash_password(SEED_ADMIN_PASSWORD)},
            email=SEED_ADMIN_EMAIL,
        )

        # Demo users
        for u in SEED_USERS:
            _, made = await _get_or_create(
                session, User, defaults={"name": u["name"]}, phone=u["phone"]
            )
            created["users"] += int(made)

        for p in SEED_PARTNERS:
            free_until = (
                today - timedelta(days=10)
                if p["free_past"]
                else today + timedelta(days=settings.DEFAULT_FREE_PERIOD_DAYS)
            )
            partner, made = await _get_or_create(
                session,
                Partner,
                defaults={
                    "contact_name": "Kontakt Osoba",
                    "contact_phone": "+38733000000",
                    "contact_email": f"{_slug(p['name'])}@example.com",
                    "fee_per_bag": settings.DEFAULT_FEE_PER_BAG,
                    "free_until": free_until,
                    "active": True,
                },
                name=p["name"],
            )
            created["partners"] += int(made)
            # Keep free_until correct even if the partner already existed.
            partner.free_until = free_until

            s = p["store"]
            store, made = await _get_or_create(
                session,
                Store,
                defaults={
                    "partner_id": partner.id,
                    "address": s["address"],
                    "municipality": s["municipality"],
                    "lat": s["lat"],
                    "lng": s["lng"],
                    "category": s["category"],
                    "active": True,
                },
                name=s["name"],
            )
            created["stores"] += int(made)

            _, made = await _get_or_create(
                session,
                PartnerStaff,
                defaults={
                    "partner_id": partner.id,
                    "password_hash": hash_password(SEED_STAFF_PASSWORD),
                    "name": "Osoblje",
                    "active": True,
                },
                email=f"{_slug(p['name'])}@staff.local",
            )
            created["staff"] += int(made)

            # Weekly plans for every day (0..6) so there is always an offer today.
            for weekday in range(7):
                _, made = await _get_or_create(
                    session,
                    WeeklyPlan,
                    defaults={
                        "quantity": 5,
                        "price": 400,
                        "original_value": 1200,
                        "pickup_start": PICKUP_START,
                        "pickup_end": PICKUP_END,
                        "bag_description": s["bag"],
                        "active": True,
                    },
                    store_id=store.id,
                    weekday=weekday,
                )
                created["plans"] += int(made)

            # Today's offer (every store has a plan for every weekday).
            _, made = await _get_or_create(
                session,
                Offer,
                defaults={
                    "quantity_total": 5,
                    "quantity_reserved": 0,
                    "price": 400,
                    "original_value": 1200,
                    "pickup_start": _local_dt(today, PICKUP_START),
                    "pickup_end": _local_dt(today, PICKUP_END),
                    "bag_description": s["bag"],
                    "status": "active",
                },
                store_id=store.id,
                date=today,
            )
            created["offers"] += int(made)

        await session.commit()

        # Report final counts
        counts = {}
        for model, label in [
            (Partner, "partners"),
            (Store, "stores"),
            (PartnerStaff, "partner_staff"),
            (WeeklyPlan, "weekly_plans"),
            (Offer, "offers"),
            (User, "users"),
            (Admin, "admins"),
        ]:
            total = await session.scalar(select(func.count()).select_from(model))
            counts[label] = total

    print("Seed complete. New rows this run:", created)
    print("Totals:", counts)
    print(f"Admin login: {SEED_ADMIN_EMAIL} / {SEED_ADMIN_PASSWORD}")
    print(f"Partner staff password (all demo staff): {SEED_STAFF_PASSWORD}")
    return created


# --- entry point ----------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    p_admin = sub.add_parser("create-admin", help="Create or update an admin login")
    p_admin.add_argument("--email", required=True)

    sub.add_parser("seed", help="Insert demo data (idempotent)")

    args = parser.parse_args()
    if args.command == "create-admin":
        asyncio.run(_create_admin(args.email))
    elif args.command == "seed":
        asyncio.run(_seed())


if __name__ == "__main__":
    main()
