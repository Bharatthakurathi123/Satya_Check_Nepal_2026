"""Public dataset & model statistics for the 'Dataset' page.

Reads the trained phishing model metadata and the source-credibility table and
exposes summary statistics. No auth — this is descriptive project information.
"""

import csv
import json
import re
from collections import Counter

from fastapi import APIRouter

import config

router = APIRouter(prefix="/dataset-stats", tags=["stats"])

_SUPPORT_RE = re.compile(r"^\s*(-?1)\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+(\d+)\s*$", re.MULTILINE)


def _phishing_model_stats() -> dict | None:
    path = config.MODEL_DIR / "phishing" / "metadata.json"
    if not path.exists():
        return None
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None

    models = meta.get("models", {})
    best = meta.get("best_model")

    # Test-set class balance, parsed from the best model's classification report.
    test_set = None
    report = models.get(best, {}).get("classification_report", "")
    supports = {label: int(count) for label, count in _SUPPORT_RE.findall(report)}
    if supports:
        phishing = supports.get("-1", 0)  # label -1 = phishing in this dataset
        legitimate = supports.get("1", 0)
        test_set = {"phishing": phishing, "legitimate": legitimate, "total": phishing + legitimate}

    return {
        "best_model": best,
        "best_f1_score": meta.get("best_f1_score"),
        "feature_count": len(meta.get("feature_columns", [])),
        "features": meta.get("feature_columns", []),
        "test_set": test_set,
        "models": [
            {
                "name": name,
                "accuracy": info.get("accuracy"),
                "f1_score": info.get("f1_score"),
                "training_seconds": info.get("training_seconds"),
            }
            for name, info in models.items()
        ],
    }


def _source_stats() -> dict | None:
    path = config.DATA_DIR / "source_scores.csv"
    if not path.exists():
        return None
    try:
        with path.open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except OSError:
        return None
    if not rows:
        return {"total": 0, "avg_score": None, "by_category": {}, "by_language": {}, "top": []}

    scores = []
    for row in rows:
        try:
            scores.append(float(row.get("score", "")))
        except (TypeError, ValueError):
            scores.append(0.0)

    top = sorted(rows, key=lambda r: float(r.get("score") or 0), reverse=True)[:10]

    return {
        "total": len(rows),
        "avg_score": round(sum(scores) / len(scores), 3) if scores else None,
        "by_category": dict(Counter((r.get("category") or "unknown") for r in rows)),
        "by_language": dict(Counter((r.get("language") or "unknown") for r in rows)),
        "top": [
            {
                "domain": r.get("domain"),
                "score": float(r.get("score") or 0),
                "category": r.get("category"),
                "language": r.get("language"),
            }
            for r in top
        ],
    }


@router.get("")
def dataset_stats():
    return {
        "phishing_model": _phishing_model_stats(),
        "sources": _source_stats(),
    }
