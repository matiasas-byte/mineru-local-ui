from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import BackgroundTasks, Body, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from .database import create_job, delete_job, get_job, init_db, list_jobs, update_job, utc_now
from .jobs import process_job
from .receipt_parser import normalize_job_outputs
from .receipt_parser.schemas import accuracy_summary
from .storage import job_output_dir, remove_job_files, safe_name, save_upload, validate_extension


app = FastAPI(title="MinerU Local UI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3001", "http://127.0.0.1:3001"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class JobOut(BaseModel):
    id: str
    filename: str
    original_filename: str
    content_type: str | None
    extension: str
    status: str
    progress_percent: int
    progress_message: str | None
    error_message: str | None
    started_at: str | None
    finished_at: str | None
    duration_seconds: float | None
    text_length: int
    page_count: int | None
    is_receipt: bool
    receipt_confidence: float | None
    normalized_json_path: str | None
    validation_report_path: str | None
    review_json_path: str | None
    needs_review: bool
    normalized_at: str | None
    reviewed_at: str | None
    created_at: str
    updated_at: str
    raw_outputs: list[str]


class JobProgress(BaseModel):
    job_id: str
    status: str
    progress_percent: int
    progress_message: str | None
    started_at: str | None
    finished_at: str | None
    duration_seconds: float | None
    error_message: str | None


class UploadResponse(BaseModel):
    jobs: list[JobOut]


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/upload", response_model=UploadResponse)
def upload_files(
    background_tasks: BackgroundTasks,
    files: Annotated[list[UploadFile], File(description="PDF or image files")],
) -> UploadResponse:
    if not files:
        raise HTTPException(status_code=400, detail="No files received")

    created_jobs = []
    for upload in files:
        try:
            extension = validate_extension(upload.filename or "")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        job_id = uuid4().hex
        output_dir = job_output_dir(job_id)
        output_dir.mkdir(parents=True, exist_ok=True)
        upload_path = save_upload(upload.file, job_id, upload.filename or "document")
        filename = safe_name(upload.filename or upload_path.name)

        job = create_job(
            {
                "id": job_id,
                "filename": filename,
                "original_filename": upload.filename or filename,
                "content_type": upload.content_type,
                "extension": extension,
                "upload_path": str(upload_path),
                "output_dir": str(output_dir),
            }
        )
        created_jobs.append(job)
        background_tasks.add_task(process_job, job_id)

    return UploadResponse(jobs=[JobOut(**job) for job in created_jobs])


@app.get("/api/jobs", response_model=list[JobOut])
def get_jobs() -> list[JobOut]:
    return [JobOut(**job) for job in list_jobs()]


@app.get("/api/jobs/{job_id}", response_model=JobOut)
def get_job_detail(job_id: str) -> JobOut:
    job = require_job(job_id)
    return JobOut(**job)


@app.get("/api/jobs/{job_id}/progress", response_model=JobProgress)
def get_job_progress(job_id: str) -> JobProgress:
    job = require_job(job_id)
    return JobProgress(
        job_id=job["id"],
        status=job["status"],
        progress_percent=job["progress_percent"],
        progress_message=job.get("progress_message"),
        started_at=job.get("started_at"),
        finished_at=job.get("finished_at"),
        duration_seconds=job.get("duration_seconds"),
        error_message=job.get("error_message"),
    )


@app.get("/api/jobs/{job_id}/original")
def get_original(job_id: str) -> FileResponse:
    job = require_job(job_id)
    path = job.get("upload_path")
    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="Original file is not available")
    return FileResponse(
        path,
        media_type=job.get("content_type") or "application/octet-stream",
        filename=job["original_filename"],
    )


@app.get("/api/jobs/{job_id}/preview", response_class=PlainTextResponse)
def get_preview(job_id: str) -> str:
    job = require_job(job_id)
    if job["status"] == "error":
        return job["error_message"] or "Processing failed"

    preview_path = job.get("preview_path")
    if not preview_path or not Path(preview_path).exists():
        raise HTTPException(status_code=404, detail="Preview is not ready")
    return Path(preview_path).read_text(encoding="utf-8", errors="replace")


@app.get("/api/jobs/{job_id}/json")
def get_json(job_id: str) -> FileResponse:
    job = require_job(job_id)
    path = job.get("result_json_path")
    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="JSON is not ready")
    return FileResponse(path, media_type="application/json", filename=f"{job_id}.result.json")


@app.get("/api/jobs/{job_id}/content-list")
def get_content_list(job_id: str) -> dict:
    job = require_job(job_id)
    path = job.get("result_json_path")
    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="Content list is not ready")
    result = Path(path).read_text(encoding="utf-8", errors="replace")
    data = json.loads(result)
    return {"content_list": data.get("content_list", [])}


@app.get("/api/jobs/{job_id}/markdown")
def get_markdown(job_id: str) -> FileResponse:
    job = require_job(job_id)
    path = job.get("markdown_path")
    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="Markdown is not available for this job")
    return FileResponse(path, media_type="text/markdown", filename=f"{job_id}.markdown.md")


@app.get("/api/jobs/{job_id}/normalized")
def get_normalized(job_id: str) -> FileResponse:
    job = require_job(job_id)
    path = job.get("review_json_path") or job.get("normalized_json_path")
    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="Normalized receipt is not ready")
    return FileResponse(path, media_type="application/json", filename=f"{job_id}.normalized_receipt.json")


@app.get("/api/jobs/{job_id}/validation")
def get_validation(job_id: str) -> FileResponse:
    job = require_job(job_id)
    path = job.get("validation_report_path")
    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="Validation report is not ready")
    return FileResponse(path, media_type="application/json", filename=f"{job_id}.validation_report.json")


@app.post("/api/jobs/{job_id}/normalize")
def normalize_job(job_id: str) -> dict:
    job = require_job(job_id)
    if not job.get("result_json_path") or not Path(job["result_json_path"]).exists():
        raise HTTPException(status_code=409, detail="result.json is not ready")

    normalized, validation = normalize_job_outputs(job)
    output_dir = Path(job["output_dir"])
    needs_review = bool(validation.get("warnings")) or validation.get("math_check", {}).get("status") not in {"ok", "unknown"}
    update_job(
        job_id,
        is_receipt=int(bool(normalized.get("is_receipt"))),
        receipt_confidence=normalized.get("receipt_confidence"),
        normalized_json_path=str(output_dir / "normalized_receipt.json"),
        validation_report_path=str(output_dir / "validation_report.json"),
        needs_review=int(needs_review),
        normalized_at=utc_now(),
    )
    return normalized


@app.put("/api/jobs/{job_id}/normalized")
def save_normalized_review(job_id: str, payload: dict = Body(...)) -> dict:
    job = require_job(job_id)
    output_dir = Path(job["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)
    review_path = output_dir / "normalized_receipt_review.json"
    payload["job_id"] = job_id
    review_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    update_job(job_id, review_json_path=str(review_path), needs_review=0, reviewed_at=utc_now())
    return payload


@app.get("/api/jobs/{job_id}/accuracy")
def get_accuracy(job_id: str) -> dict:
    job = require_job(job_id)
    normalized = read_json_file(job.get("review_json_path") or job.get("normalized_json_path"))
    validation = read_json_file(job.get("validation_report_path"))
    return accuracy_summary(job_id, normalized, validation, bool(job.get("needs_review")))


@app.delete("/api/jobs/{job_id}")
def delete_job_endpoint(job_id: str) -> dict[str, str]:
    job = require_job(job_id)
    remove_job_files(job.get("upload_path"), job.get("output_dir"))
    delete_job(job_id)
    return {"status": "deleted"}


def require_job(job_id: str) -> dict:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


def read_json_file(path: str | None) -> dict | None:
    if not path or not Path(path).exists():
        return None
    return json.loads(Path(path).read_text(encoding="utf-8", errors="replace"))
