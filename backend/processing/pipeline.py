"""Turn a recording into notes and a transcript-based chat assistant."""

from typing import Callable

from backend.processing.rag_engine import build_rag_chain
from backend.processing.notes import extract_notes, generate_title, summarize
from backend.processing.transcriber import transcribe_all
from backend.processing.audio import process_input


def run_pipeline(
    source: str,
    language: str = "english",
    *,
    collection_name: str | None = None,
    download_directory: str = "downloads",
    on_stage: Callable[[str], None] | None = None,
) -> dict:
    def stage(message: str) -> None:
        if on_stage:
            on_stage(message)

    stage("Preparing the recording")
    chunks = process_input(source, download_directory=download_directory)
    stage("Listening and transcribing")
    transcript = transcribe_all(chunks, language)
    stage("Writing your summary")
    title = generate_title(transcript)
    summary = summarize(transcript)
    stage("Finding actions, decisions, and questions")
    notes = extract_notes(transcript)
    stage("Preparing your video assistant")
    return {
        "title": title,
        "transcript": transcript,
        "summary": summary,
        **notes,
        "rag_chain": build_rag_chain(transcript, collection_name=collection_name),
    }
