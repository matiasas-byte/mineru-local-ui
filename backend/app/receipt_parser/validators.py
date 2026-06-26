from __future__ import annotations

from typing import Any


def validate_receipt(payroll: dict[str, Any], concepts: list[dict[str, Any]]) -> dict[str, Any]:
    total_with = sum_amount(concepts, "with_discount")
    total_without = sum_amount(concepts, "without_discount")
    total_deductions = sum_amount(concepts, "deduction")

    detected_with = payroll.get("total_with_discount")
    detected_without = payroll.get("total_without_discount")
    detected_deductions = payroll.get("total_deductions")
    detected_net = payroll.get("net_amount")
    expected_net = None
    if detected_with is not None and detected_without is not None and detected_deductions is not None:
        expected_net = round(detected_with + detected_without - detected_deductions, 2)
    elif concepts:
        expected_net = round(total_with + total_without - total_deductions, 2)

    difference = None
    status = "unknown"
    if expected_net is not None and detected_net is not None:
        difference = round(expected_net - detected_net, 2)
        status = status_for_difference(abs(difference))

    warnings = []
    compare_total(warnings, "total_with_discount", detected_with, total_with)
    compare_total(warnings, "total_without_discount", detected_without, total_without)
    compare_total(warnings, "total_deductions", detected_deductions, total_deductions)

    return {
        "math_check": {
            "expected_net": expected_net,
            "detected_net": detected_net,
            "difference": difference,
            "status": status,
        },
        "concept_totals": {
            "with_discount": round(total_with, 2),
            "without_discount": round(total_without, 2),
            "deductions": round(total_deductions, 2),
        },
        "field_confidence_avg": 0.0,
        "concepts_confidence_avg": 0.0,
        "warnings": warnings,
    }


def sum_amount(concepts: list[dict[str, Any]], key: str) -> float:
    return round(sum(float(concept.get(key) or 0) for concept in concepts), 2)


def compare_total(warnings: list[str], name: str, detected: float | None, calculated: float) -> None:
    if detected is None or not calculated:
        return
    difference = abs(round(detected - calculated, 2))
    if difference >= 100:
        warnings.append(f"{name}: diferencia de {difference:.2f} contra suma de conceptos.")


def status_for_difference(difference: float) -> str:
    if difference < 1:
        return "ok"
    if difference < 100:
        return "warning"
    return "error"
