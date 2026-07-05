"""ORM models: users, persisted verification/phishing results, and feedback."""

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="user", nullable=False)  # "user" | "admin"
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    verifications: Mapped[list["Verification"]] = relationship(back_populates="user")
    phishing_checks: Mapped[list["PhishingCheck"]] = relationship(back_populates="user")
    feedback: Mapped[list["Feedback"]] = relationship(
        back_populates="user", foreign_keys="Feedback.user_id"
    )


class Verification(Base):
    __tablename__ = "verifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True, nullable=False)

    claim: Mapped[str] = mapped_column(Text, nullable=False)
    detected_language: Mapped[str | None] = mapped_column(String(40), nullable=True)
    verdict: Mapped[str | None] = mapped_column(String(80), nullable=True)
    final_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    ai_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    reasoning: Mapped[str | None] = mapped_column(Text, nullable=True)
    processing_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Full response payload so history detail can reopen the exact result.
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    user: Mapped["User | None"] = relationship(back_populates="verifications")
    feedback: Mapped[list["Feedback"]] = relationship(back_populates="verification")


class PhishingCheck(Base):
    __tablename__ = "phishing_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True, nullable=False)

    url: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verdict: Mapped[str | None] = mapped_column(String(40), nullable=True)
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    final_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    page_fetch_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    processing_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Full response payload so history detail can reopen the exact result.
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    user: Mapped["User | None"] = relationship(back_populates="phishing_checks")
    feedback: Mapped[list["Feedback"]] = relationship(back_populates="phishing_check")


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True, nullable=False)

    target_type: Mapped[str] = mapped_column(String(20), nullable=False)  # "verify" | "phishing"
    verification_id: Mapped[int | None] = mapped_column(ForeignKey("verifications.id"), index=True, nullable=True)
    phishing_check_id: Mapped[int | None] = mapped_column(ForeignKey("phishing_checks.id"), index=True, nullable=True)

    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # thumbs up/down
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)  # "report wrong result" details

    # Admin follow-up: a reply the reporting user can read back, plus triage state.
    status: Mapped[str] = mapped_column(String(20), default="new", nullable=False)  # "new" | "resolved"
    admin_reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replied_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    user: Mapped["User | None"] = relationship(back_populates="feedback", foreign_keys=[user_id])
    replied_by: Mapped["User | None"] = relationship(foreign_keys=[replied_by_id])
    verification: Mapped["Verification | None"] = relationship(back_populates="feedback")
    phishing_check: Mapped["PhishingCheck | None"] = relationship(back_populates="feedback")
