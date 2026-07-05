"""User feedback / 'report wrong result' (requires login)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.account_schemas import FeedbackOut, FeedbackRequest, MyFeedbackItem
from database import get_db
from models import Feedback, PhishingCheck, User, Verification
from security import get_current_user

router = APIRouter(prefix="/feedback", tags=["feedback"])


def describe_target(db: Session, feedback: Feedback) -> tuple[int | None, str | None, str | None]:
    """Resolve a feedback row to (target_id, short target text, target verdict)."""
    if feedback.target_type == "verify" and feedback.verification_id:
        v = db.get(Verification, feedback.verification_id)
        return feedback.verification_id, (v.claim or "")[:160] if v else None, v.verdict if v else None
    if feedback.phishing_check_id:
        p = db.get(PhishingCheck, feedback.phishing_check_id)
        return feedback.phishing_check_id, p.url if p else None, p.verdict if p else None
    return None, None, None


@router.post("", response_model=FeedbackOut, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    feedback = Feedback(
        user_id=user.id,
        target_type=payload.target_type,
        is_correct=payload.is_correct,
        reason=payload.reason,
    )

    if payload.target_type == "verify":
        if db.get(Verification, payload.target_id) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Verification not found.")
        feedback.verification_id = payload.target_id
    else:  # "phishing"
        if db.get(PhishingCheck, payload.target_id) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Phishing check not found.")
        feedback.phishing_check_id = payload.target_id

    db.add(feedback)
    db.commit()
    db.refresh(feedback)

    return FeedbackOut(
        id=feedback.id,
        target_type=feedback.target_type,
        target_id=payload.target_id,
        is_correct=feedback.is_correct,
        reason=feedback.reason,
        created_at=feedback.created_at,
    )


@router.get("/mine", response_model=list[MyFeedbackItem])
def my_feedback(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The current user's submitted feedback, with any admin reply attached."""
    rows = db.scalars(
        select(Feedback)
        .where(Feedback.user_id == user.id)
        .order_by(Feedback.created_at.desc())
    ).all()

    items = []
    for r in rows:
        target_id, target_text, target_verdict = describe_target(db, r)
        items.append(
            MyFeedbackItem(
                id=r.id,
                created_at=r.created_at,
                target_type=r.target_type,
                target_id=target_id,
                target_text=target_text,
                target_verdict=target_verdict,
                is_correct=r.is_correct,
                reason=r.reason,
                status=r.status,
                admin_reply=r.admin_reply,
                replied_at=r.replied_at,
            )
        )
    return items
