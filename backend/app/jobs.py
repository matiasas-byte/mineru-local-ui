from __future__ import annotations

from .database import get_job, update_job
from .mineru_runner import run_mineru


def process_job(job_id: str) -> None:
    job = get_job(job_id)
    if job is None:
        return

    try:
        run_mineru(job)
    except Exception as exc:
        update_job(job_id, status="error", error_message=str(exc))
