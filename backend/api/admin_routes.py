"""Admin / research dashboard endpoints (admin role required)."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.account_schemas import FeedbackReplyRequest, UserUpdateRequest
from api.feedback_routes import describe_target
from database import get_db
from models import Feedback, PhishingCheck, User, Verification
from security import require_admin

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _distribution(db: Session, column) -> dict[str, int]:
    rows = db.execute(select(column, func.count()).group_by(column)).all()
    return {(key or "unknown"): count for key, count in rows}


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)

    def count(model) -> int:
        return db.scalar(select(func.count()).select_from(model)) or 0

    return {
        "totals": {
            "users": count(User),
            "verifications": count(Verification),
            "phishing_checks": count(PhishingCheck),
            "feedback": count(Feedback),
        },
        "last_7_days": {
            "verifications": db.scalar(
                select(func.count()).select_from(Verification).where(Verification.created_at >= week_ago)
            ) or 0,
            "phishing_checks": db.scalar(
                select(func.count()).select_from(PhishingCheck).where(PhishingCheck.created_at >= week_ago)
            ) or 0,
        },
        "verify_verdicts": _distribution(db, Verification.verdict),
        "phishing_verdicts": _distribution(db, PhishingCheck.verdict),
        "avg_verify_confidence": db.scalar(select(func.avg(Verification.confidence))),
        "avg_phishing_risk": db.scalar(select(func.avg(PhishingCheck.risk_score))),
        "feedback_correct": db.scalar(
            select(func.count()).select_from(Feedback).where(Feedback.is_correct.is_(True))
        ) or 0,
        "feedback_incorrect": db.scalar(
            select(func.count()).select_from(Feedback).where(Feedback.is_correct.is_(False))
        ) or 0,
        "wrong_result_reports": db.scalar(
            select(func.count()).select_from(Feedback).where(Feedback.is_correct.is_(False))
        ) or 0,
    }


@router.get("/activity")
def activity(
    days: int = Query(default=30, ge=1, le=180),
    db: Session = Depends(get_db),
):
    """Per-day counts of verifications and phishing scans for a line chart."""
    since = datetime.now(timezone.utc) - timedelta(days=days)

    def daily(model) -> dict[str, int]:
        rows = db.execute(
            select(func.date(model.created_at), func.count())
            .where(model.created_at >= since)
            .group_by(func.date(model.created_at))
        ).all()
        return {str(day): count for day, count in rows}

    verify_map = daily(Verification)
    phishing_map = daily(PhishingCheck)

    today = datetime.now(timezone.utc).date()
    series = []
    for offset in range(days, -1, -1):
        day = (today - timedelta(days=offset)).isoformat()
        series.append({
            "date": day[5:],  # MM-DD for a compact axis
            "verifications": verify_map.get(day, 0),
            "phishing_checks": phishing_map.get(day, 0),
        })
    return series


def _count_by_user(db: Session, model) -> dict[int, int]:
    rows = db.execute(
        select(model.user_id, func.count()).where(model.user_id.isnot(None)).group_by(model.user_id)
    ).all()
    return {user_id: count for user_id, count in rows}


@router.get("/users")
def list_users(
    admin: User = Depends(require_admin),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    users = db.scalars(
        select(User).order_by(User.created_at.desc()).limit(limit).offset(offset)
    ).all()
    verify_counts = _count_by_user(db, Verification)
    phishing_counts = _count_by_user(db, PhishingCheck)
    feedback_counts = _count_by_user(db, Feedback)
    return [
        {
            "id": u.id,
            "email": u.email,
            "name": u.name,
            "role": u.role,
            "is_active": u.is_active,
            "created_at": u.created_at,
            "is_self": u.id == admin.id,
            "verifications": verify_counts.get(u.id, 0),
            "phishing_checks": phishing_counts.get(u.id, 0),
            "feedback": feedback_counts.get(u.id, 0),
        }
        for u in users
    ]


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Change a user's role or active state. Admins cannot lock themselves out."""
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target.id == admin.id and (
        (payload.role is not None and payload.role != "admin")
        or payload.is_active is False
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot demote or deactivate your own account.",
        )
    if payload.role is not None:
        target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active
    db.commit()
    db.refresh(target)
    return {
        "id": target.id,
        "email": target.email,
        "name": target.name,
        "role": target.role,
        "is_active": target.is_active,
        "created_at": target.created_at,
    }


@router.get("/verifications")
def list_verifications(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(Verification).order_by(Verification.created_at.desc()).limit(limit).offset(offset)
    ).all()
    return [
        {
            "id": r.id,
            "created_at": r.created_at,
            "user_id": r.user_id,
            "claim": r.claim[:200],
            "detected_language": r.detected_language,
            "verdict": r.verdict,
            "final_score": r.final_score,
            "confidence": r.confidence,
        }
        for r in rows
    ]


@router.get("/phishing-checks")
def list_phishing_checks(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(PhishingCheck).order_by(PhishingCheck.created_at.desc()).limit(limit).offset(offset)
    ).all()
    return [
        {
            "id": r.id,
            "created_at": r.created_at,
            "user_id": r.user_id,
            "url": r.url,
            "domain": r.domain,
            "verdict": r.verdict,
            "risk_score": r.risk_score,
        }
        for r in rows
    ]


def _feedback_dict(db: Session, r: Feedback) -> dict:
    target_id, target_text, target_verdict = describe_target(db, r)
    reporter = db.get(User, r.user_id) if r.user_id else None
    replier = db.get(User, r.replied_by_id) if r.replied_by_id else None
    return {
        "id": r.id,
        "created_at": r.created_at,
        "user_id": r.user_id,
        "user_email": reporter.email if reporter else None,
        "user_name": reporter.name if reporter else None,
        "target_type": r.target_type,
        "target_id": target_id,
        "is_correct": r.is_correct,
        "reason": r.reason,
        "target_text": target_text,
        "target_verdict": target_verdict,
        "status": r.status,
        "admin_reply": r.admin_reply,
        "replied_at": r.replied_at,
        "replied_by": replier.name or replier.email if replier else None,
    }


@router.get("/feedback")
def list_feedback(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    query = select(Feedback).order_by(Feedback.created_at.desc())
    if status_filter in ("new", "resolved"):
        query = query.where(Feedback.status == status_filter)
    rows = db.scalars(query.limit(limit).offset(offset)).all()
    return [_feedback_dict(db, r) for r in rows]


@router.get("/feedback/{feedback_id}")
def get_feedback(feedback_id: int, db: Session = Depends(get_db)):
    row = db.get(Feedback, feedback_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feedback not found.")
    return _feedback_dict(db, row)


@router.post("/feedback/{feedback_id}/reply")
def reply_feedback(
    feedback_id: int,
    payload: FeedbackReplyRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    row = db.get(Feedback, feedback_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feedback not found.")
    row.admin_reply = payload.message.strip()
    row.replied_at = datetime.now(timezone.utc)
    row.replied_by_id = admin.id
    row.status = "resolved" if payload.resolved else "new"
    db.commit()
    db.refresh(row)
    return _feedback_dict(db, row)


@router.patch("/feedback/{feedback_id}")
def update_feedback_status(
    feedback_id: int,
    resolved: bool = Query(...),
    db: Session = Depends(get_db),
):
    """Toggle triage state (resolve / reopen) without leaving a reply."""
    row = db.get(Feedback, feedback_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feedback not found.")
    row.status = "resolved" if resolved else "new"
    db.commit()
    db.refresh(row)
    return _feedback_dict(db, row)
