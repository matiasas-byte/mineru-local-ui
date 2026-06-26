from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .amounts import parse_argentine_amount
from .confidence import average, score_for
from .concept_parser import parse_concepts
from .detector import detect_receipt
from .validators import validate_receipt


OCR_REPLACEMENTS = {
    "Compieto": "Completo",
    "Cone": "Concepto",
    "C.U.LL": "C.U.I.L",
    "C.UIT": "C.U.I.T.",
    "ANSeSCABA": "ANSeS CABA",
    "yduplicado": "y duplicado",
    "LCTArt.140J": "LCT Art. 140",
    "PAMI$": "PAMI $",
    "AAFF$": "AAFF $",
    "ART$": "ART $",
}


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.parts.append(data.strip())

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"tr", "td", "th", "p", "br"}:
            self.parts.append("\n")

    def text(self) -> str:
        return " ".join(part for part in self.parts if part)


def normalize_job_outputs(job: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    result_path = Path(job["result_json_path"])
    result = json.loads(result_path.read_text(encoding="utf-8", errors="replace"))
    normalized, validation = build_normalized_receipt(job, result)

    output_dir = Path(job["output_dir"])
    normalized_path = output_dir / "normalized_receipt.json"
    validation_path = output_dir / "validation_report.json"
    normalized_path.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")
    validation_path.write_text(json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8")
    return normalized, validation


def build_normalized_receipt(job: dict[str, Any], result: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    markdown = result.get("markdown") or ""
    text = result.get("text") or ""
    content_list = result.get("content_list") or []
    html = extract_html(content_list) or markdown
    source_text = normalize_text(" ".join([html_to_text(html), markdown, text]))

    detection = detect_receipt(source_text, markdown, html)
    field_scores: dict[str, float] = {}

    def field(name: str, value: Any, score: float | None = None) -> Any:
        field_scores[name] = score_for(value) if score is None else score
        return value

    company = {
        "name": field("company.name", extract_company_name(source_text)),
        "cuit": field("company.cuit", extract_identifier(source_text, "CUIT")),
        "address": field("company.address", extract_address(source_text)),
        "city": field("company.city", extract_city(source_text), 0.6 if extract_city(source_text) else 0.0),
        "social_security_box": field("company.social_security_box", extract_after_label(source_text, r"Caja jubilatoria", stop=r"(?:Nro|Numero|Apellido|CUIL)")),
        "registration_number": field("company.registration_number", extract_after_label(source_text, r"Nro\.?\s*Inscripci[oó]n", stop=r"(?:Apellido|CUIL|Legajo)")),
    }
    employee = {
        "full_name": field("employee.full_name", extract_after_label(source_text, r"Apellido y nombre/s?", stop=r"(?:Legajo|CUIL|Contrataci[oó]n)")),
        "cuil": field("employee.cuil", extract_identifier(source_text, "CUIL")),
        "legajo": field("employee.legajo", extract_after_label(source_text, r"Legajo", stop=r"(?:CUIL|Contrataci[oó]n|Ingreso)")),
        "category": field("employee.category", extract_category(source_text)),
        "section": field("employee.section", extract_after_label(source_text, r"Secci[oó]n", stop=r"(?:Periodo|Concepto|Categor[ií]a)")),
        "hire_date": field("employee.hire_date", extract_after_label(source_text, r"Ingreso", stop=r"(?:Remuneraci[oó]n|Categoria|Categor[ií]a)")),
        "contract_type": field("employee.contract_type", extract_after_label(source_text, r"Contrataci[oó]n", stop=r"(?:Ingreso|Remuneraci[oó]n)")),
    }

    concepts = parse_concepts(source_text, result.get("tables") or [])
    payroll = {
        "period": field("payroll.period", extract_after_label(source_text, r"Periodo liquidado", stop=r"(?:Concepto|Lugar|Neto)")),
        "payment_place": field("payroll.payment_place", extract_payment_place(source_text), 0.8 if extract_payment_place(source_text) else 0.0),
        "payment_date": field("payroll.payment_date", extract_payment_date(source_text), 0.8 if extract_payment_date(source_text) else 0.0),
        "deposit_date": field("payroll.deposit_date", extract_after_label(source_text, r"Fecha de dep[oó]sito", stop=r"(?:Total|SIPA|PAMI|$)")),
        "bank": field("payroll.bank", extract_after_label(source_text, r"Banco", stop=r"(?:Fecha|Total|SIPA|$)")),
        "gross_reference_salary": field("payroll.gross_reference_salary", extract_amount_after(source_text, r"Remuneraci[oó]n")),
        "total_with_discount": field("payroll.total_with_discount", extract_total(source_text, ["Total con descuento", "Con descuento"])),
        "total_without_discount": field("payroll.total_without_discount", extract_total(source_text, ["Total sin descuento", "Sin descuento"])),
        "total_deductions": field("payroll.total_deductions", extract_total(source_text, ["Total deducciones", "Deducciones"])),
        "net_amount": field("payroll.net_amount", extract_amount_after(source_text, r"Neto")),
        "net_amount_text": field("payroll.net_amount_text", extract_net_text(source_text), 0.8 if extract_net_text(source_text) else 0.0),
    }

    contributions = extract_employer_contributions(source_text)
    raw_sources = {
        "mineru_text_used": bool(text),
        "mineru_markdown_used": bool(markdown),
        "mineru_html_used": bool(html),
        "mineru_content_list_used": bool(content_list),
    }
    validation = validate_receipt(payroll, concepts)
    validation["field_confidence_avg"] = average(field_scores.values())
    validation["concepts_confidence_avg"] = average(concept.get("confidence", 0.0) for concept in concepts)
    validation["warnings"].extend(detection_warning(detection, concepts))

    normalized = {
        "job_id": job["id"],
        "filename": job["original_filename"],
        "document_type": "recibo_sueldo_argentina" if detection["is_receipt"] else "unknown",
        "is_receipt": detection["is_receipt"],
        "receipt_confidence": detection["confidence"],
        "detected_keywords": detection["detected_keywords"],
        "company": company,
        "employee": employee,
        "payroll": payroll,
        "concepts": concepts,
        "employer_contributions": contributions,
        "validation": validation,
        "raw_sources": raw_sources,
    }
    return normalized, validation


def normalize_text(value: str) -> str:
    text = value or ""
    for source, target in OCR_REPLACEMENTS.items():
        text = text.replace(source, target)
    text = re.sub(r"(C\.?U\.?I\.?T\.?|C\.?U\.?I\.?L\.?)(\d)", r"\1 \2", text, flags=re.IGNORECASE)
    text = re.sub(r"([A-Za-zÁÉÍÓÚÜÑáéíóúüñ])(\d{1,2}/\d{1,2}/\d{4})", r"\1 \2", text)
    text = re.sub(r"(\d)([A-Za-zÁÉÍÓÚÜÑáéíóúüñ])", r"\1 \2", text)
    text = re.sub(r"([a-záéíóúñ])([A-ZÁÉÍÓÚÑ])", r"\1 \2", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def html_to_text(html: str) -> str:
    parser = TextExtractor()
    parser.feed(html or "")
    return normalize_text(parser.text())


def extract_html(content_list: list[Any]) -> str:
    html_parts = []
    for item in content_list:
        if isinstance(item, dict):
            body = item.get("table_body") or item.get("html")
            if isinstance(body, str):
                html_parts.append(body)
    return "\n".join(html_parts)


def extract_identifier(text: str, label: str) -> str | None:
    label_pattern = r"C\.?\s*U\.?\s*I\.?\s*T\.?" if label == "CUIT" else r"C\.?\s*U\.?\s*I\.?\s*L\.?"
    pattern = rf"{label_pattern}\s*[:\-]?\s*(\d{{2}}[-\s]?\d{{8}}[-\s]?\d|\d{{11}})"
    match = re.search(pattern, text, re.IGNORECASE)
    if not match:
        return None
    digits = re.sub(r"\D", "", match.group(1))
    if len(digits) != 11:
        return match.group(1).strip()
    return f"{digits[:2]}-{digits[2:10]}-{digits[10]}"


def extract_after_label(text: str, label: str, *, stop: str) -> str | None:
    pattern = rf"{label}\s*:?\s*(.+?)(?=\s+{stop}\b|$)"
    match = re.search(pattern, text, re.IGNORECASE)
    if not match:
        return None
    value = cleanup_value(match.group(1))
    return value or None


def extract_company_name(text: str) -> str | None:
    match = re.search(r"^(.{3,80}?)\s+C\.?\s*U\.?\s*I\.?\s*T\.?", text, re.IGNORECASE)
    return cleanup_value(match.group(1)) if match else None


def extract_address(text: str) -> str | None:
    match = re.search(r"\d{2}-?\d{8}-?\d\s+(.+?)(?:Caja jubilatoria|Nro\.?\s*Inscripci[oó]n|Apellido)", text, re.IGNORECASE)
    return cleanup_value(match.group(1)) if match else None


def extract_city(text: str) -> str | None:
    if re.search(r"\bCABA\b", text, re.IGNORECASE):
        return "CABA"
    return None


def extract_category(text: str) -> str | None:
    value = extract_after_label(text, r"Categor[ií]a", stop=r"(?:Secci[oó]n|Periodo|Concepto)")
    if value:
        return value
    match = re.search(r"(Vigilador General|Supervisor Maestranza|MAESTRANZA)", text, re.IGNORECASE)
    return cleanup_value(match.group(1)) if match else None


def extract_payment_place(text: str) -> str | None:
    match = re.search(r"Lugar y fecha de pago:\s*([^,]+),", text, re.IGNORECASE)
    return cleanup_value(match.group(1)) if match else None


def extract_payment_date(text: str) -> str | None:
    match = re.search(r"Lugar y fecha de pago:\s*[^,]+,\s*(\d{1,2}/\d{1,2}/\d{4})", text, re.IGNORECASE)
    return match.group(1) if match else None


def extract_amount_after(text: str, label: str) -> float | None:
    match = re.search(rf"{label}\s*:?\s*\$?\s*(-?\d[\d.,]*,\d{{2}}|-?\d[\d.]*\.\d{{2}})", text, re.IGNORECASE)
    return parse_argentine_amount(match.group(1)) if match else None


def extract_total(text: str, labels: list[str]) -> float | None:
    for label in labels:
        amount = extract_amount_after(text, re.escape(label))
        if amount is not None:
            return amount
    return None


def extract_net_text(text: str) -> str | None:
    match = re.search(r"Son pesos:\s*(.+?)(?:Importe neto|Recib[ií]|Ley|$)", text, re.IGNORECASE)
    return cleanup_value(match.group(1)) if match else None


def extract_employer_contributions(text: str) -> dict[str, Any]:
    total = extract_amount_after(text, r"Total de Conceptos abonados por el empleador.*?")
    items = []
    for name, value in re.findall(r"\b(SIPA|PAMI|AAFF|FNE|OS|ART|SCVO|FAS|CONT SOM ART 58|CONT SOM COMISE)\s*\$?\s*(-?\d[\d.,]*,\d{2}|-?\d[\d.]*\.\d{2})", text, flags=re.IGNORECASE):
        items.append({"name": name.upper(), "amount": parse_argentine_amount(value)})
    return {"total": total, "items": items}


def cleanup_value(value: str | None) -> str | None:
    if value is None:
        return None
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value).strip(" :-")
    return value or None


def detection_warning(detection: dict[str, Any], concepts: list[dict[str, Any]]) -> list[str]:
    warnings = []
    if not detection["is_receipt"]:
        warnings.append("El documento no alcanza el umbral minimo de palabras clave de recibo.")
    if not concepts:
        warnings.append("No se detectaron conceptos estructurados.")
    return warnings
