import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class RateLimitHit(Base):
    """One row per counted action (BRIEF rule 18). Counted in PostgreSQL, not memory."""

    __tablename__ = "rate_limit_hits"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    key: Mapped[str] = mapped_column(String(160), index=True)  # e.g. "login:ip:1.2.3.4"
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
