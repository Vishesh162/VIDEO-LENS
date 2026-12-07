"""Health, analysis jobs, cancellation, and transcript chat endpoints."""

import os
import re
import uuid
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from backend import jobs as state
from backend.uploads import read_json, read_analysis_input

router = APIRouter()
ID_PATTERN = re.compile(r"[a-f0-9]{32}")


@router.get("/api/health")
def health():
    return {"status": "ready", "service": "AI Video Assistant"}


@router.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    if not ID_PATTERN.fullmatch(job_id):
        raise HTTPException(404, "This endpoint could not be found.")
    with state.state_lock:
        if job_id not in state.jobs:
            raise HTTPException(404, "This analysis could not be found.")
        return state.public_job(state.jobs[job_id])


@router.delete("/api/jobs/{job_id}")
def cancel_job(job_id: str):
    with state.state_lock:
        if not ID_PATTERN.fullmatch(job_id) or job_id not in state.jobs:
            raise HTTPException(404, "This analysis could not be found.")
        job = state.jobs[job_id]
        if job["status"] in {"queued", "processing"}:
            job.update(status="cancelled", stage="Analysis cancelled")
        return {"status": job["status"]}


@router.post("/api/analyze", status_code=202)
async def create_analysis(request: Request):
    if not state.upload_lock.acquire(blocking=False):
        raise HTTPException(
            429, "Another recording is uploading. Please try again shortly."
        )
    job_id = uuid.uuid4().hex
    folder = state.UPLOAD_ROOT / job_id
    try:
        with state.state_lock:
            active = sum(
                job["status"] in {"queued", "processing"} for job in state.jobs.values()
            )
            if active >= int(os.getenv("MAX_ACTIVE_JOBS", "1")):
                raise HTTPException(
                    429,
                    "The assistant is working through the current recordings. Please try again shortly.",
                )
        source, language, kind, name = await read_analysis_input(request, folder)
        folder.mkdir(parents=True, exist_ok=True)
        with state.state_lock:
            state.jobs[job_id] = {
                "id": job_id,
                "status": "queued",
                "stage": "Waiting for the assistant",
            }
        request.app.state.executor.submit(
            state.analyze_job, job_id, source, language, kind, name, folder
        )
        return state.public_job(state.jobs[job_id])
    except BaseException:
        state.cleanup_upload(folder)
        with state.state_lock:
            state.jobs.pop(job_id, None)
        raise
    finally:
        state.upload_lock.release()


@router.post("/api/sessions/{session_id}/chat")
async def chat(session_id: str, request: Request):
    if not ID_PATTERN.fullmatch(session_id):
        raise HTTPException(404, "This endpoint could not be found.")
    data = await read_json(request)
    question = data.get("question", "")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 2000:
        raise ValueError("Write a question of 1 to 2000 characters.")
    with state.state_lock:
        session = state.sessions.get(session_id)
    if not session:
        raise HTTPException(
            410,
            "This temporary assistant session has ended. Analyze the recording again. Download a PDF before leaving the page to keep your notes.",
        )
    answer = await run_in_threadpool(session.invoke, question.strip())
    return {"answer": answer}
