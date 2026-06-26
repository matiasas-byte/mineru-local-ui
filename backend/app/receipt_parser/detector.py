from __future__ import annotations

import re
import unicodedata


KEYWORDS = [
    "CUIT",
    "CUIL",
    "Legajo",
    "Remuneracion",
    "Periodo liquidado",
    "Concepto",
    "Deducciones",
    "Neto",
    "Lugar y fecha de pago",
    "Fecha de deposito",
    "Sueldo basico",
    "Jubilacion",
    "I.N.S.S.J.P.",
    "Obra social",
]


def detect_receipt(text: str, markdown: str = "", html: str = "") -> dict:
    haystack = normalize_for_search(" ".join([text or "", markdown or "", html or ""]))
    detected = []
    for keyword in KEYWORDS:
        pattern = normalize_for_search(keyword)
        if pattern in haystack:
            detected.append(keyword)

    confidence = min(1.0, round(len(detected) / 8, 4))
    return {
        "is_receipt": len(detected) >= 4,
        "confidence": confidence,
        "detected_keywords": detected,
    }


def normalize_for_search(value: str) -> str:
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = value.upper()
    value = re.sub(r"[^A-Z0-9]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    value = value.replace("C U I T", "CUIT")
    value = value.replace("C U I L", "CUIL")
    value = value.replace("I N S S J P", "INSSJP")
    return value
