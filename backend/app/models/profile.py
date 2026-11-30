from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, String
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = (CheckConstraint("cardinality(keywords) <= 20 AND consent", name="approved_profile"),)

    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    phone_identifier: Mapped[str | None] = mapped_column(String(64), unique=True)
    name: Mapped[str | None] = mapped_column(String(80))
    language: Mapped[str | None] = mapped_column(String(12))
    locality: Mapped[str | None] = mapped_column(String(80))
    keywords: Mapped[list[str]] = mapped_column(ARRAY(String(32)))
    consent: Mapped[bool] = mapped_column(Boolean)
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
