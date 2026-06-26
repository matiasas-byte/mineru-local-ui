from __future__ import annotations

import json
import os
import re
import subprocess
import traceback
from pathlib import Path
from typing import Any

from .database import seconds_between, update_job, utc_now
from .receipt_parser import normalize_job_outputs


TEXT_KEYS = {
    "text",
    "content",
    "markdown",
    "md_content",
    "para_text",
    "line_text",
    "span_text",
}


def run_mineru(job: dict[str, Any]) -> None:
    job_id = job["id"]
    input_path = Path(job["upload_path"])
    output_dir = Path(job["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)

    log_path = output_dir / "process.log"
    backend = os.getenv("MINERU_BACKEND", "pipeline")
    command = ["mineru", "-p", str(input_path), "-o", str(output_dir), "-b", backend]

    started_at = utc_now()
    update_job(
        job_id,
        status="processing",
        progress_percent=20,
        progress_message="Iniciando procesamiento con MinerU.",
        started_at=started_at,
        finished_at=None,
        duration_seconds=None,
        log_path=str(log_path),
        error_message=None,
    )

    try:
        update_job(
            job_id,
            status="extracting",
            progress_percent=50,
            progress_message="Procesando documento con MinerU...",
        )
        with log_path.open("w", encoding="utf-8", errors="replace") as log:
            log.write(f"$ {' '.join(command)}\n\n")
            log.flush()
            completed = subprocess.run(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )

        if completed.returncode != 0:
            raise RuntimeError(f"MinerU finished with exit code {completed.returncode}")

        update_job(
            job_id,
            status="normalizing",
            progress_percent=75,
            progress_message="Normalizando salidas de MinerU.",
        )
        artifacts = collect_artifacts(output_dir)
        markdown = read_markdown(artifacts["markdown_path"])
        text, pages, source_json = extract_result_text(artifacts["json_files"], markdown)
        content_list = extract_content_list(artifacts["content_list_files"])
        tables = extract_tables(artifacts["json_files"], markdown, content_list)
        result_path = output_dir / "result.json"
        preview_path = output_dir / "preview.txt"
        markdown_path = artifacts["markdown_path"]
        if markdown_path is None:
            markdown_path = output_dir / "markdown.md"
            markdown = markdown or text
            markdown_path.write_text(markdown, encoding="utf-8")

        update_job(
            job_id,
            progress_percent=90,
            progress_message="Generando preview y JSON final.",
        )
        raw_outputs = [
            str(path.relative_to(output_dir)).replace("\\", "/")
            for path in output_dir.rglob("*")
            if path.is_file()
        ]
        finished_at = utc_now()
        duration = seconds_between(started_at, finished_at)

        normalized = {
            "job_id": job_id,
            "filename": job["original_filename"],
            "file_type": job["extension"],
            "status": "completed",
            "started_at": started_at,
            "finished_at": finished_at,
            "duration_seconds": duration,
            "text": text,
            "markdown": markdown,
            "pages": pages,
            "tables": tables,
            "content_list": content_list,
            "raw_outputs": sorted(raw_outputs),
        }
        if source_json is not None:
            normalized["source_json"] = str(source_json.relative_to(output_dir)).replace("\\", "/")

        result_path.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")
        preview_path.write_text(text, encoding="utf-8")
        receipt_updates = run_receipt_normalization({**job, "result_json_path": str(result_path), "output_dir": str(output_dir)})

        update_job(
            job_id,
            status="completed",
            progress_percent=100,
            progress_message="Procesamiento completado.",
            error_message=None,
            finished_at=finished_at,
            duration_seconds=duration,
            result_json_path=str(result_path),
            preview_path=str(preview_path),
            markdown_path=str(markdown_path),
            raw_outputs=sorted(raw_outputs),
            text_length=len(text),
            page_count=len(pages) if pages else None,
            **receipt_updates,
        )
    except Exception as exc:
        error_message = str(exc)
        finished_at = utc_now()
        current_job = job
        duration = None
        if current_job.get("started_at") or started_at:
            duration = seconds_between(started_at, finished_at)
        with log_path.open("a", encoding="utf-8", errors="replace") as log:
            log.write("\n\n[mineru-local-ui] Error\n")
            log.write(error_message)
            log.write("\n")
            log.write(traceback.format_exc())

        update_job(
            job_id,
            status="error",
            progress_percent=100,
            progress_message="El procesamiento fallo.",
            error_message=error_message,
            finished_at=finished_at,
            duration_seconds=duration,
            log_path=str(log_path),
        )


def collect_artifacts(output_dir: Path) -> dict[str, Any]:
    json_files = sorted(
        path for path in output_dir.rglob("*.json") if path.name.lower() != "result.json"
    )
    markdown_files = sorted(output_dir.rglob("*.md"), key=lambda path: path.stat().st_size, reverse=True)
    content_list_files = [
        path for path in json_files if "content" in path.stem.lower() and "list" in path.stem.lower()
    ]
    return {
        "json_files": json_files,
        "markdown_path": markdown_files[0] if markdown_files else None,
        "content_list_files": content_list_files,
    }


def read_markdown(markdown_path: Path | None) -> str:
    if not markdown_path or not markdown_path.exists():
        return ""
    return markdown_path.read_text(encoding="utf-8", errors="replace").strip()


def extract_result_text(json_files: list[Path], markdown: str) -> tuple[str, list[Any], Path | None]:
    if markdown:
        text = markdown_to_plain_text(markdown)
        pages, source_json = extract_pages(json_files)
        return text, pages, source_json

    best_text = ""
    best_pages: list[Any] = []
    best_source: Path | None = None
    for path in json_files:
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError:
            continue

        text = "\n".join(collect_text(data)).strip()
        pages = find_pages(data)
        if len(text) > len(best_text):
            best_text = text
            best_pages = pages
            best_source = path

    return best_text, best_pages, best_source


def markdown_to_plain_text(markdown: str) -> str:
    text = re.sub(r"```.*?```", "", markdown, flags=re.DOTALL)
    text = re.sub(r"!\[[^\]]*]\([^)]+\)", "", text)
    text = re.sub(r"\[([^\]]+)]\([^)]+\)", r"\1", text)
    text = re.sub(r"[*_`#>~-]", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pages(json_files: list[Path]) -> tuple[list[Any], Path | None]:
    for path in json_files:
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError:
            continue
        pages = find_pages(data)
        if pages:
            return pages, path
    return [], json_files[0] if json_files else None


def find_pages(value: Any) -> list[Any]:
    if isinstance(value, dict):
        for key in ("pages", "pdf_info", "page_info"):
            candidate = value.get(key)
            if isinstance(candidate, list):
                return candidate
        for child in value.values():
            pages = find_pages(child)
            if pages:
                return pages
    elif isinstance(value, list):
        for item in value:
            pages = find_pages(item)
            if pages:
                return pages
    return []


def collect_text(value: Any) -> list[str]:
    chunks: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if key in TEXT_KEYS and isinstance(child, str) and child.strip():
                chunks.append(child.strip())
            else:
                chunks.extend(collect_text(child))
    elif isinstance(value, list):
        for item in value:
            chunks.extend(collect_text(item))
    return chunks


def extract_content_list(content_list_files: list[Path]) -> list[Any]:
    for path in content_list_files:
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError:
            continue
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("content_list", "contents", "items"):
                if isinstance(data.get(key), list):
                    return data[key]
            return [data]
    return []


def extract_tables(json_files: list[Path], markdown: str, content_list: list[Any]) -> list[dict[str, Any]]:
    tables = find_structured_tables(content_list)
    if tables:
        return tables

    for path in json_files:
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError:
            continue
        tables = find_structured_tables(data)
        if tables:
            return tables

    return parse_markdown_tables(markdown)


def find_structured_tables(value: Any) -> list[dict[str, Any]]:
    tables: list[dict[str, Any]] = []
    if isinstance(value, dict):
        if isinstance(value.get("headers"), list) and isinstance(value.get("rows"), list):
            tables.append({"headers": value["headers"], "rows": value["rows"]})
        elif value.get("type") == "table":
            table_body = value.get("table_body") or value.get("html") or value.get("text") or value.get("content")
            if isinstance(table_body, str):
                parsed = parse_markdown_tables(table_body)
                if parsed:
                    tables.extend(parsed)
                else:
                    tables.append({"headers": ["Tabla"], "rows": [[table_body]]})
        for child in value.values():
            tables.extend(find_structured_tables(child))
    elif isinstance(value, list):
        for item in value:
            tables.extend(find_structured_tables(item))
    return tables


def parse_markdown_tables(markdown: str) -> list[dict[str, Any]]:
    tables: list[dict[str, Any]] = []
    lines = markdown.splitlines()
    index = 0
    while index < len(lines) - 1:
        header = lines[index].strip()
        separator = lines[index + 1].strip()
        if is_markdown_table_row(header) and is_markdown_separator(separator):
            headers = split_markdown_row(header)
            rows: list[list[str]] = []
            index += 2
            while index < len(lines) and is_markdown_table_row(lines[index].strip()):
                rows.append(split_markdown_row(lines[index].strip()))
                index += 1
            tables.append({"headers": headers, "rows": rows})
            continue
        index += 1
    return tables


def is_markdown_table_row(line: str) -> bool:
    return line.startswith("|") and line.endswith("|") and line.count("|") >= 2


def is_markdown_separator(line: str) -> bool:
    if not is_markdown_table_row(line):
        return False
    cells = split_markdown_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell.strip()) for cell in cells)


def split_markdown_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def run_receipt_normalization(job: dict[str, Any]) -> dict[str, Any]:
    try:
        normalized, validation = normalize_job_outputs(job)
        output_dir = Path(job["output_dir"])
        needs_review = bool(validation.get("warnings")) or validation.get("math_check", {}).get("status") not in {"ok", "unknown"}
        return {
            "is_receipt": int(bool(normalized.get("is_receipt"))),
            "receipt_confidence": normalized.get("receipt_confidence"),
            "normalized_json_path": str(output_dir / "normalized_receipt.json"),
            "validation_report_path": str(output_dir / "validation_report.json"),
            "needs_review": int(needs_review),
            "normalized_at": utc_now(),
        }
    except Exception as exc:
        log_path = Path(job["output_dir"]) / "process.log"
        with log_path.open("a", encoding="utf-8", errors="replace") as log:
            log.write("\n\n[mineru-local-ui] Receipt normalization skipped\n")
            log.write(str(exc))
            log.write("\n")
        return {}
