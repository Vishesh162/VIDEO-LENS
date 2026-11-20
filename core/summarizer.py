from langchain_text_splitters import RecursiveCharacterTextSplitter
from core.llm import build_text_chain, get_llm


def split_transcript(transcript: str) -> list[str]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=3000, chunk_overlap=200)
    return splitter.split_text(transcript)


def summarize(transcript: str) -> str:
    llm = get_llm()
    map_chain = build_text_chain(
        "Summarize this portion of a meeting transcript concisely in English, regardless of the transcript language.",
        llm,
    )
    chunk_summaries = [map_chain.invoke(chunk) for chunk in split_transcript(transcript)]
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
