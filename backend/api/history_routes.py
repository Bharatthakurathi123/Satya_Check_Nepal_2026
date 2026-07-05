"""Per-user verification & phishing history (requires login)."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.account_schemas import HistoryResponse
from database import get_db
from models import PhishingCheck, User, Verification
from security import get_current_user

router = APIRouter(prefix="/history", tags=["history"])


@router.get("", response_model=HistoryResponse)
def get_history(
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verifications = db.scalars(
        select(Verification)
        .where(Verification.user_id == user.id)
        .order_by(Verification.created_at.desc())
        .limit(limit)
    ).all()

    phishing_checks = db.scalars(
        select(PhishingCheck)
        .where(PhishingCheck.user_id == user.id)
        .order_by(PhishingCheck.created_at.desc())
        .limit(limit)
    ).all()

    return HistoryResponse(verifications=verifications, phishing_checks=phishing_checks)


@router.get("/{target_type}/{item_id}")
def get_history_item(
    target_type: str,
    item_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return the full stored result for one of the user's own items."""
    if target_type == "verify":
        row = db.get(Verification, item_id)
    elif target_type == "phishing":
        row = db.get(PhishingCheck, item_id)
    else:
        raise HTTPException(status_code=404, detail="Unknown history type.")

    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Item not found.")

    return {"type": target_type, "result": row.result}
