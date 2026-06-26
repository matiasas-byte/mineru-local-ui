from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import BinaryIO

from .database import DATA_DIR


UPLOAD_DIR = DATA_DIR / "uploads"
OUTPUT_DIR = DATA_DIR / "outputs"
ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}


def ensure_data_dirs() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def extension_for(filename: str) -> str:
    return Path(filename).suffix.lower().lstrip(".")


def validate_extension(filename: str) -> str:
    extension = extension_for(filename)
    if extension not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise ValueError(f"Extension not allowed: .{extension or 'unknown'}. Allowed: {allowed}")
    return extension


def safe_name(filename: str) -> str:
    name = Path(filename).name.strip() or "document"
    stem = Path(name).stem
    suffix = Path(name).suffix.lower()
    clean_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-") or "document"
    return f"{clean_stem}{suffix}"


def job_output_dir(job_id: str) -> Path:
    return OUTPUT_DIR / job_id


def save_upload(file_obj: BinaryIO, job_id: str, filename: str) -> Path:
    ensure_data_dirs()
    target_name = f"{job_id}_{safe_name(filename)}"
    target_path = UPLOAD_DIR / target_name
    with target_path.open("wb") as destination:
        shutil.copyfileobj(file_obj, destination)
    return target_path


def remove_job_files(upload_path: str | None, output_dir: str | None) -> None:
    if upload_path:
        path = Path(upload_path)
        if path.exists() and path.is_file() and UPLOAD_DIR in path.parents:
            path.unlink()

    if output_dir:
        path = Path(output_dir)
        if path.exists() and path.is_dir() and OUTPUT_DIR in path.parents:
            shutil.rmtree(path)
