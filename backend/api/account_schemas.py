"""Pydantic shapes for accounts, history, feedback, and admin responses."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


# --- Auth ---
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str | None = Field(default=None, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    email: EmailStr
    name: str | None
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Feedback ---
class FeedbackRequest(BaseModel):
    target_type: Literal["verify", "phishing"]
    target_id: int
    is_correct: bool | None = None
    reason: str | None = Field(default=None, max_length=2000)


class FeedbackOut(BaseModel):
    id: int
    target_type: str
    target_id: int
    is_correct: bool | None
    reason: str | None
    created_at: datetime


class MyFeedbackItem(BaseModel):
    """A user's own feedback, including any reply an admin has left."""

    id: int
    created_at: datetime
    target_type: str
    target_id: int | None
    target_text: str | None
    target_verdict: str | None
    is_correct: bool | None
    reason: str | None
    status: str
    admin_reply: str | None
    replied_at: datetime | None


# --- Admin: feedback moderation & user management ---
class FeedbackReplyRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    resolved: bool = True


class UserUpdateRequest(BaseModel):
    role: Literal["user", "admin"] | None = None
    is_active: bool | None = None


# --- History ---
class VerificationHistoryItem(BaseModel):
    id: int
    created_at: datetime
    claim: str
    detected_language: str | None
    verdict: str | None
    final_score: float | None
    confidence: float | None

    model_config = {"from_attributes": True}


class PhishingHistoryItem(BaseModel):
    id: int
    created_at: datetime
    url: str
    domain: str | None
    verdict: str | None
    risk_score: float | None

    model_config = {"from_attributes": True}


class HistoryResponse(BaseModel):
    verifications: list[VerificationHistoryItem]
    phishing_checks: list[PhishingHistoryItem]
