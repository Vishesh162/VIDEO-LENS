"""Temporary jobs and chat sessions, shared by the API and its single worker."""

import logging
import os
import re
import shutil
import threading
import time
from concurrent.futures import CancelledError
from datetime import datetime, timezone
from pathlib import Path

from backend.settings import PROJECT_ROOT
from backend.processing.transcriber import TranscriptionError
from backend.processing.audio import AudioProcessingError

UPLOAD_ROOT = PROJECT_ROOT / ".web_uploads"
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "3600"))
MAX_FINISHED_JOBS = 32
jobs: dict[str, dict] = {}
sessions: dict[str, object] = {}
state_lock = threading.RLock()
upload_lock = threading.Lock()
logger = logging.getLogger("video-assistant")


def expire_sessions() -> None:
    with state_lock:
        finished = sorted(
            (key for key, job in jobs.items() if "_finished_at" in job),
            key=lambda key: jobs[key]["_finished_at"],
        )
        for index, key in enumerate(finished):
            if (
                time.monotonic() - jobs[key]["_finished_at"] >= SESSION_TTL_SECONDS
                or index < len(finished) - MAX_FINISHED_JOBS
            ):
                jobs.pop(key, None)
                sessions.pop(key, None)


def public_job(job: dict) -> dict:
    return {key: value for key, value in job.items() if not key.startswith("_")}


def cleanup_upload(folder: Path) -> None:
    # Only remove a generated job directory, never an arbitrary supplied path.
    resolved = folder.resolve()
    if resolved.parent == UPLOAD_ROOT.resolve() and re.fullmatch(
        r"[a-f0-9]{32}", resolved.name
    ):
        shutil.rmtree(resolved, ignore_errors=True)


def analyze_job(
    job_id: str, source: str, language: str, kind: str, name: str, folder: Path
) -> None:
    def stage(message: str) -> None:
        with state_lock:
            if jobs[job_id]["status"] == "cancelled":
                raise CancelledError()
            jobs[job_id].update(status="processing", stage=message)

    try:
        stage("Preparing the recording")
        # Import providers only when someone starts a real analysis.
        from backend.processing.pipeline import run_pipeline

        result = run_pipeline(
            source,
            language,
            collection_name=f"video-{job_id}",
            download_directory=str(folder),
            on_stage=stage,
        )
        record = {
            key: str(result.get(key, ""))
            for key in (
                "title",
                "transcript",
                "summary",
                "action_items",
                "key_decisions",
                "open_questions",
            )
        }
        record.update(
            id=job_id,
            language=language,
            source_kind=kind,
            source_name=name,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        if kind == "youtube":
            record["source_url"] = source
        with state_lock:
            if jobs[job_id]["status"] == "cancelled":
                raise CancelledError()
            sessions[job_id] = result["rag_chain"]
            jobs[job_id].update(
                status="complete", stage="Your notes are ready", result=record
            )
    except CancelledError:
        with state_lock:
            jobs[job_id].update(status="cancelled", stage="Analysis cancelled")
    except Exception as error:
        logger.exception("Analysis failed for job %s", job_id)
        with state_lock:
            if jobs[job_id]["status"] != "cancelled":
                message = (
                    str(error)
                    if isinstance(error, (TranscriptionError, AudioProcessingError))
                    else "This recording couldn’t be processed. Please try again or contact the server owner."
                )
                jobs[job_id].update(
                    status="failed", stage="Unable to complete analysis", error=message
                )
    finally:
        # Finish cleanup before expiration is allowed to remove this job.
        cleanup_upload(folder)
        with state_lock:
            jobs[job_id]["_finished_at"] = time.monotonic()
