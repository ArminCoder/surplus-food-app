import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

# --- Auth ---


class OtpRequest(BaseModel):
    phone: str


class OtpVerify(BaseModel):
    phone: str
    code: str


class UserMeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    phone: str | None
    name: str | None


class UserMeUpdate(BaseModel):
    name: str | None = None


# --- Offers ---


class StoreSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    category: str
    address: str
    municipality: str
    lat: float
    lng: float
    photo_url: str | None
    description: str | None


class OfferSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    date: date
    price: int
    original_value: int
    pickup_start: datetime
    pickup_end: datetime
    bag_description: str
    status: str


class OfferListItem(BaseModel):
    offer: OfferSummary
    store: StoreSummary
    bags_left: int
    distance_km: float | None = None


# --- Reservations ---


class ReserveRequest(BaseModel):
    quantity: int = 1


class RatingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    stars: int
    comment: str | None


class RatingCreate(BaseModel):
    stars: int
    comment: str | None = None


class ReservationRead(BaseModel):
    id: uuid.UUID
    status: str
    quantity: int
    pickup_code: str
    price_snapshot: int
    created_at: datetime
    cancelled_at: datetime | None
    can_cancel: bool
    can_rate: bool = False
    rating: RatingRead | None = None
    offer: OfferSummary
    store: StoreSummary
