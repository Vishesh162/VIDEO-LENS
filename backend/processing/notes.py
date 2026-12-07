"""Generate the title, summary, and structured note sections."""

from langchain_text_splitters import RecursiveCharacterTextSplitter
from backend.processing.llm import build_text_chain, get_llm


def summarize(transcript: str) -> str:
    llm = get_llm()
    map_chain = build_text_chain(
        "Summarize this portion of a meeting transcript concisely in English, regardless of the transcript language.",
        llm,
    )
    chunks = RecursiveCharacterTextSplitter(
        chunk_size=3000, chunk_overlap=200
    ).split_text(transcript)
    chunk_summaries = [map_chain.invoke(chunk) for chunk in chunks]
    combined = "\n\n".join(chunk_summaries)
    combined_chain = build_text_chain(
        "You are an expert meeting summarizer. Combine these partial summaries "
        "into one final professional meeting summary in English using bullet points, "
        "regardless of the source language.",
        llm,
    )
    return combined_chain.invoke(combined)


def generate_title(transcript: str) -> str:
    title_chain = build_text_chain(
        "Based on the meeting transcript, generate a short professional meeting title "
        "(max 8 words). Write the title in English, regardless of the transcript language. "
        "Only return the title, nothing else."
    )
    return title_chain.invoke(transcript[:2000])


SECTION_PROMPTS = {
    "action_items": (
        "You are an expert meeting analyst. From the meeting transcript, "
        "extract all action items. For each provide:\n"
        "- Task description\n- Owner (who is responsible)\n"
        "- Deadline (if mentioned, else write 'Not specified')\n\n"
        "Format as a numbered list. If none found say 'No action items found.'"
    ),
    "key_decisions": (
        "You are an expert meeting analyst. From the meeting transcript, "
        "extract all key decisions made. Format as a numbered list. "
        "If none found say 'No key decisions found.'"
    ),
    "open_questions": (
        "From the meeting transcript, extract all unresolved questions "
        "or topics needing follow-up. Format as a numbered list. "
        "If none found say 'No open questions found.'"
    ),
}


def extract_notes(transcript: str) -> dict[str, str]:
    return {
        name: build_text_chain(
            prompt
            + "\nWrite all output in English, regardless of the transcript language."
        ).invoke(transcript)
        for name, prompt in SECTION_PROMPTS.items()
    }
