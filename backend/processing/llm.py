import os
from backend import settings  # Load .env before reading provider settings.
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate


def get_llm():
    provider = {
        name: (os.getenv(name) or "").strip()
        for name in ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL")
    }
    if any(provider.values()):
        if not all(provider.values()):
            raise ValueError(
                "Set LLM_API_KEY, LLM_MODEL, and LLM_BASE_URL together for your OpenAI-compatible provider."
            )
        return ChatOpenAI(
            model=provider["LLM_MODEL"],
            api_key=provider["LLM_API_KEY"],
            base_url=provider["LLM_BASE_URL"],
            temperature=0.3,
        )
    # Keep existing installations working until they opt into generic settings.
    return ChatOpenAI(
        model="deepseek-v4-flash-0731",
        api_key=os.getenv("ROUTIX_API_KEY"),
        base_url="https://routixai.online/v1",
        temperature=0.3,
    )


def build_text_chain(system_prompt: str, llm=None):
    return (
        ChatPromptTemplate.from_messages(
            [
                ("system", system_prompt),
                ("human", "{text}"),
            ]
        )
        | (llm or get_llm())
        | StrOutputParser()
    )
