from __future__ import annotations

from typing import Any


def accuracy_summary(job_id: str, normalized: dict[str, Any] | None, validation: dict[str, Any] | None, needs_review: bool) -> dict[str, Any]:
    normalized = normalized or {}
    validation = validation or {}
    math_check = validation.get("math_check") or normalized.get("validation", {}).get("math_check", {})
    return {
        "job_id": job_id,
        "is_receipt": bool(normalized.get("is_receipt")),
        "receipt_confidence": normalized.get("receipt_confidence") or 0,
        "field_confidence_avg": validation.get("field_confidence_avg") or normalized.get("validation", {}).get("field_confidence_avg") or 0,
        "concepts_confidence_avg": validation.get("concepts_confidence_avg") or normalized.get("validation", {}).get("concepts_confidence_avg") or 0,
        "validation_status": math_check.get("status") or "unknown",
        "needs_review": needs_review,
        "warnings": validation.get("warnings") or normalized.get("validation", {}).get("warnings") or [],
    }
