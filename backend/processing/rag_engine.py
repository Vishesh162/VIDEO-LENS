
import os
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from backend.processing.llm import get_llm
from backend.processing.transcript_search import build_retriever

def format_docs(docs):
    return "\n\n".join(doc.page_content for doc in docs)

def build_rag_chain(transcript:str, *, collection_name: str | None = None):

    if os.getenv("RAG_BACKEND", "memory") == "vector":
        from backend.processing.vector_stores import build_vector_store
        vector_store = build_vector_store(transcript, collection_name=collection_name)
        retriever = vector_store.as_retriever(search_type="similarity", search_kwargs={"k": 4})
    else:
        retriever = build_retriever(transcript, k=4)

    prompt = ChatPromptTemplate.from_messages(

        [(
            "system",
            """You are an expert meeting assistant. Answer the user's question 
based ONLY on the meeting transcript context provided below.

If the answer is not found in the context, say: 
"I could not find this information in the meeting transcript."

Always be concise and precise. If quoting someone, mention it clearly.
Answer in English unless the user explicitly requests another language.

Context from meeting transcript:
{context}""",
        ),
        ("human", "{question}"),
    ]
    )

    return (

        {"context" : retriever | RunnableLambda(format_docs),
         "question": RunnablePassthrough()
         }
         | prompt | get_llm() | StrOutputParser()
    )
