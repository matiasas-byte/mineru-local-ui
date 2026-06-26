from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
DB_PATH = DATA_DIR / "jobs.db"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect() -> Iterable[sqlite3.Connection]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                original_filename TEXT NOT NULL,
                content_type TEXT,
                extension TEXT NOT NULL,
                upload_path TEXT NOT NULL,
                output_dir TEXT NOT NULL,
                status TEXT NOT NULL,
                progress_percent INTEGER NOT NULL DEFAULT 0,
                progress_message TEXT,
                error_message TEXT,
                started_at TEXT,
                finished_at TEXT,
                duration_seconds REAL,
                log_path TEXT,
                result_json_path TEXT,
                preview_path TEXT,
                markdown_path TEXT,
                raw_outputs_json TEXT NOT NULL DEFAULT '[]',
                text_length INTEGER NOT NULL DEFAULT 0,
                page_count INTEGER,
                is_receipt INTEGER NOT NULL DEFAULT 0,
                receipt_confidence REAL,
                normalized_json_path TEXT,
                validation_report_path TEXT,
                review_json_path TEXT,
                needs_review INTEGER NOT NULL DEFAULT 0,
                normalized_at TEXT,
                reviewed_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        migrate_jobs_table(conn)
        normalize_existing_progress(conn)


def migrate_jobs_table(conn: sqlite3.Connection) -> None:
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(jobs)").fetchall()}
    columns = {
        "progress_percent": "INTEGER NOT NULL DEFAULT 0",
        "progress_message": "TEXT",
        "started_at": "TEXT",
        "finished_at": "TEXT",
        "duration_seconds": "REAL",
        "page_count": "INTEGER",
        "is_receipt": "INTEGER NOT NULL DEFAULT 0",
        "receipt_confidence": "REAL",
        "normalized_json_path": "TEXT",
        "validation_report_path": "TEXT",
        "review_json_path": "TEXT",
        "needs_review": "INTEGER NOT NULL DEFAULT 0",
        "normalized_at": "TEXT",
        "reviewed_at": "TEXT",
    }
    for name, definition in columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE jobs ADD COLUMN {name} {definition}")


def normalize_existing_progress(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        UPDATE jobs
        SET progress_percent = 100,
            progress_message = COALESCE(progress_message, 'Procesamiento completado.')
        WHERE status = 'completed' AND progress_percent < 100
        """
    )
    conn.execute(
        """
        UPDATE jobs
        SET progress_percent = 100,
            progress_message = COALESCE(progress_message, 'El procesamiento fallo.')
        WHERE status = 'error' AND progress_percent < 100
        """
    )


def row_to_job(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None

    job = dict(row)
    job["raw_outputs"] = json.loads(job.pop("raw_outputs_json") or "[]")
    job["is_receipt"] = bool(job.get("is_receipt"))
    job["needs_review"] = bool(job.get("needs_review"))
    return job


def create_job(job: dict[str, Any]) -> dict[str, Any]:
    now = utc_now()
    values = {
        **job,
        "status": "queued",
        "progress_percent": 10,
        "progress_message": "En cola para procesar.",
        "error_message": None,
        "started_at": None,
        "finished_at": None,
        "duration_seconds": None,
        "log_path": None,
        "result_json_path": None,
        "preview_path": None,
        "markdown_path": None,
        "raw_outputs_json": "[]",
        "text_length": 0,
        "page_count": None,
        "is_receipt": 0,
        "receipt_confidence": None,
        "normalized_json_path": None,
        "validation_report_path": None,
        "review_json_path": None,
        "needs_review": 0,
        "normalized_at": None,
        "reviewed_at": None,
        "created_at": now,
        "updated_at": now,
    }
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO jobs (
                id, filename, original_filename, content_type, extension,
                upload_path, output_dir, status, progress_percent, progress_message,
                error_message, started_at, finished_at, duration_seconds, log_path,
                result_json_path, preview_path, markdown_path, raw_outputs_json,
                text_length, page_count, is_receipt, receipt_confidence,
                normalized_json_path, validation_report_path, review_json_path,
                needs_review, normalized_at, reviewed_at, created_at, updated_at
            )
            VALUES (
                :id, :filename, :original_filename, :content_type, :extension,
                :upload_path, :output_dir, :status, :progress_percent, :progress_message,
                :error_message, :started_at, :finished_at, :duration_seconds, :log_path,
                :result_json_path, :preview_path, :markdown_path, :raw_outputs_json,
                :text_length, :page_count, :is_receipt, :receipt_confidence,
                :normalized_json_path, :validation_report_path, :review_json_path,
                :needs_review, :normalized_at, :reviewed_at, :created_at, :updated_at
            )
            """,
            values,
        )
    created = get_job(job["id"])
    if created is None:
        raise RuntimeError("Failed to create job")
    return created


def list_jobs() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC").fetchall()
    return [job for row in rows if (job := row_to_job(row)) is not None]


def get_job(job_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return row_to_job(row)


def update_job(job_id: str, **updates: Any) -> dict[str, Any] | None:
    if not updates:
        return get_job(job_id)

    if "raw_outputs" in updates:
        updates["raw_outputs_json"] = json.dumps(updates.pop("raw_outputs"), ensure_ascii=False)

    updates["updated_at"] = utc_now()
    assignments = ", ".join(f"{key} = :{key}" for key in updates)
    values = {**updates, "id": job_id}

    with connect() as conn:
        conn.execute(f"UPDATE jobs SET {assignments} WHERE id = :id", values)
    return get_job(job_id)


def delete_job(job_id: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))


def seconds_between(started_at: str, finished_at: str) -> float:
    started = datetime.fromisoformat(started_at)
    finished = datetime.fromisoformat(finished_at)
    return round((finished - started).total_seconds(), 3)
