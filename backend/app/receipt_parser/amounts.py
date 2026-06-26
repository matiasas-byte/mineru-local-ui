from __future__ import annotations

import re


def parse_argentine_amount(value: str | None) -> float | None:
    if not value:
        return None
    text = str(value).strip()
    text = text.replace("$", "").replace(" ", "")
    text = re.sub(r"[^0-9,.\-]", "", text)
    if not text or text in {"-", ",", "."}:
        return None

    sign = -1 if text.startswith("-") else 1
    text = text.lstrip("-")
    if "," in text:
        normalized = text.replace(".", "").replace(",", ".")
    else:
        parts = text.split(".")
        if len(parts) > 1 and len(parts[-1]) == 2:
            normalized = "".join(parts[:-1]) + "." + parts[-1]
        else:
            normalized = text.replace(".", "")

    try:
        return round(sign * float(normalized), 2)
    except ValueError:
        return None
