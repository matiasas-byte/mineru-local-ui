from __future__ import annotations

import re
from typing import Any

from .amounts import parse_argentine_amount


DEDUCTION_HINTS = [
    "JUBILACION",
    "I.N.S.S.J.P",
    "INSSJP",
    "OBRA SOCIAL",
    "ANTICIPO",
    "EMBARGO",
    "RETENCION",
    "APORTE",
]
WITHOUT_DISCOUNT_HINTS = [
    "VIATICOS",
    "NO REM",
    "NO REMUNERATIVA",
    "ASIGN EXT",
    "DTO.APC",
]


def parse_concepts(text: str, tables: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    table_concepts = parse_markdown_like_tables(tables or [])
    if table_concepts:
        return table_concepts

    lines = candidate_lines(text)
    concepts: list[dict[str, Any]] = []
    for line in lines:
        concept = parse_concept_line(line, len(concepts) + 1)
        if concept:
            concepts.append(concept)
    return concepts


def parse_markdown_like_tables(tables: list[dict[str, Any]]) -> list[dict[str, Any]]:
    concepts: list[dict[str, Any]] = []
    for table in tables:
        headers = [str(header).lower() for header in table.get("headers", [])]
        if not any("concept" in header for header in headers):
            continue
        for row in table.get("rows", []):
            raw = " ".join(str(cell) for cell in row)
            concept = parse_concept_line(raw, len(concepts) + 1)
            if concept:
                concepts.append(concept)
    return concepts


def candidate_lines(text: str) -> list[str]:
    text = re.sub(r"(?<!\d)(\d{1,4})(?=[A-ZÁÉÍÓÚÑ])", r"\n\1 ", text)
    text = re.sub(r"\s+(?=\d{1,4}\s+[A-ZÁÉÍÓÚÑ])", "\n", text)
    lines = [line.strip() for line in text.splitlines()]
    if len(lines) <= 1:
        lines = re.split(r"(?=\b\d{1,4}\s+[A-ZÁÉÍÓÚÑ])", text)
    return [line.strip() for line in lines if re.match(r"^\d{1,4}\s+", line.strip())]


def parse_concept_line(line: str, line_number: int) -> dict[str, Any] | None:
    raw = re.sub(r"\s+", " ", line).strip()
    match = re.match(r"^(\d{1,4})\s+(.+)$", raw)
    if not match:
        return None

    code = match.group(1)
    body = match.group(2).strip()
    amount_matches = list(re.finditer(r"-?\d{1,3}(?:\.\d{3})*(?:,\d{2})|-?\d+(?:\.\d{3})+\.\d{2}|-?\d+,\d{2}", body))
    amounts = [(m.group(0), parse_argentine_amount(m.group(0)), m.start(), m.end()) for m in amount_matches]
    if not amounts:
        return {
            "line_number": line_number,
            "code": code,
            "description": body,
            "unit": None,
            "with_discount": None,
            "without_discount": None,
            "deduction": None,
            "raw_line": raw,
            "confidence": 0.4,
        }

    description = body[: amount_matches[0].start()].strip(" -")
    unit = None
    money = amounts
    if len(amounts) > 1 and amounts[0][1] is not None and abs(amounts[0][1]) <= 31:
        unit = amounts[0][1]
        money = amounts[1:]

    target_amount = money[-1][1] if money else None
    with_discount = without_discount = deduction = None
    upper_desc = description.upper()
    if any(hint in upper_desc for hint in DEDUCTION_HINTS) or re.search(r"\bO\.?S\.?\b", upper_desc):
        deduction = target_amount
    elif any(hint in upper_desc for hint in WITHOUT_DISCOUNT_HINTS):
        without_discount = target_amount
    else:
        with_discount = target_amount

    confidence = 0.95 if description and target_amount is not None else 0.6
    return {
        "line_number": line_number,
        "code": code,
        "description": description,
        "unit": unit,
        "with_discount": with_discount,
        "without_discount": without_discount,
        "deduction": deduction,
        "raw_line": raw,
        "confidence": confidence,
    }
