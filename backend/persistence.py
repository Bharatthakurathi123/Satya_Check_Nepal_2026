"""Write verification / phishing results to the database.

These helpers open their own short-lived session so they are safe to call from
background tasks and worker threads (the streaming endpoints), independent of the
request-scoped session. Each returns the new row id, or None if persistence
fails — recording history must never break the actual verification response.
"""

from models import PhishingCheck, Verification
from database import SessionLocal


def record_verification(result: dict, claim: str, user_id: int | None) -> int | None:
    try:
        with SessionLocal() as db:
            row = Verification(
                user_id=user_id,
                claim=claim,
                detected_language=result.get("detected_language"),
                verdict=result.get("verdict"),
                final_score=result.get("final_score"),
                confidence=result.get("confidence"),
                ai_available=bool(result.get("ai_available", True)),
                status=result.get("status"),
                reasoning=result.get("reasoning"),
                processing_ms=result.get("processing_ms"),
                result=result,
            )
            db.add(row)
            db.commit()
            db.refresh(row)
            return row.id
    except Exception as exc:  # pragma: no cover - logged, never fatal
        print(f"persistence.record_verification failed: {exc}")
        return None


def record_phishing(result: dict, url: str, user_id: int | None) -> int | None:
    try:
        with SessionLocal() as db:
            row = PhishingCheck(
                user_id=user_id,
                url=url,
                normalized_url=result.get("normalized_url"),
                domain=result.get("domain"),
                verdict=result.get("verdict"),
                risk_score=result.get("risk_score"),
                confidence=result.get("confidence"),
                final_probability=result.get("final_probability"),
                page_fetch_status=result.get("page_fetch_status"),
                processing_ms=result.get("processing_ms"),
                result=result,
            )
            db.add(row)
            db.commit()
            db.refresh(row)
            return row.id
    except Exception as exc:  # pragma: no cover - logged, never fatal
        print(f"persistence.record_phishing failed: {exc}")
        return None
