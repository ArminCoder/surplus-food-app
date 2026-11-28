"""SQLAlchemy models. Importing this package registers every table on Base.metadata
(used by Alembic autogenerate and the test schema)."""

from app.models.admin import Admin
from app.models.enums import BlockSource, OfferStatus, ReservationStatus, StoreCategory
from app.models.offer import Offer, Rating, Reservation
from app.models.partner import Partner, PartnerStaff, Store, WeeklyPlan
from app.models.rate_limit import RateLimitHit
from app.models.user import OtpCode, User

__all__ = [
    "Admin",
    "BlockSource",
    "OfferStatus",
    "ReservationStatus",
    "StoreCategory",
    "Offer",
    "Rating",
    "Reservation",
    "Partner",
    "PartnerStaff",
    "Store",
    "WeeklyPlan",
    "RateLimitHit",
    "OtpCode",
    "User",
]
