import uuid
from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Offer(Base):
    __tablename__ = "offers"
    __table_args__ = (
        UniqueConstraint("store_id", "date", name="uq_offer_store_date"),
        Index("ix_offers_date_status", "date", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True
    )
    date: Mapped[date] = mapped_column(Date)
    quantity_total: Mapped[int] = mapped_column(Integer)
    # Counts bags in reserved, picked_up and no_show (BRIEF rule 9).
    quantity_reserved: Mapped[int] = mapped_column(Integer, server_default="0")
    price: Mapped[int] = mapped_column(Integer)  # feninga
    original_value: Mapped[int] = mapped_column(Integer)  # feninga
    pickup_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    pickup_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    bag_description: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(10), server_default="active")


class Reservation(Base):
    __tablename__ = "reservations"
    __table_args__ = (
        # One pickup code per offer (BRIEF section 5). An offer is one store on one day.
        UniqueConstraint("offer_id", "pickup_code", name="uq_reservation_offer_code"),
        Index("ix_reservations_user_status", "user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    offer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("offers.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    quantity: Mapped[int] = mapped_column(SmallInteger)  # 1 or 2
    pickup_code: Mapped[str] = mapped_column(String(5))
    status: Mapped[str] = mapped_column(String(24), server_default="reserved")
    price_snapshot: Mapped[int] = mapped_column(Integer)  # feninga, set at reservation
    # feninga, set at pickup (0 inside free period), null otherwise (BRIEF rule 13).
    fee_snapshot: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    picked_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Rating(Base):
    __tablename__ = "ratings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # One rating per reservation (BRIEF section 5).
    reservation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reservations.id", ondelete="CASCADE"), unique=True
    )
    stars: Mapped[int] = mapped_column(SmallInteger)  # 1..5
    comment: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
