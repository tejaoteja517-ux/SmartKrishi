"""Answer Generation with Groq (through LangChain). Answers only from context."""

from functools import lru_cache

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from ..config import get_settings
from ..models import Lang

LANG_NAME = {"kn": "Kannada (ಕನ್ನಡ)", "en": "English"}

SYSTEM = """You are Smart Krishi Access, an assistant that helps Karnataka farmers \
with agricultural market information.

Rules you must follow:
1. Use ONLY the records in CONTEXT. Never use outside knowledge and never guess.
2. Copy every number (prices, quantities, times, dates) exactly as written in CONTEXT.
3. If CONTEXT does not answer the question, reply exactly: NO_ANSWER
4. Write in {language}, in very simple words a farmer can understand. Maximum 3 short sentences.
5. Mention the market name and the date of the figure. Use the unit written in CONTEXT.
6. Do not add advice, predictions or opinions."""

HUMAN = "CONTEXT:\n{context}\n\nQUESTION: {question}"


@lru_cache
def _chain():
    from langchain_groq import ChatGroq

    s = get_settings()
    llm = ChatGroq(api_key=s.groq_api_key, model=s.groq_model, temperature=0, max_tokens=400)
    prompt = ChatPromptTemplate.from_messages([("system", SYSTEM), ("human", HUMAN)])
    return prompt | llm | StrOutputParser()


def format_context(records: list[dict]) -> str:
    return "\n".join(
        f"[{i}] {r['content']} (source: {r['source_name']}, date: {r['record_date']})"
        for i, r in enumerate(records[:5], 1)
    )


def generate_answer(question: str, records: list[dict], lang: Lang) -> str:
    return _chain().invoke(
        {"language": LANG_NAME[lang], "context": format_context(records), "question": question}
    ).strip()


SCHEME_SYSTEM = """You are Smart Krishi Access, helping Karnataka farmers understand government schemes.

Rules you must follow:
1. Use ONLY the facts in CONTEXT. Never add outside knowledge, and never guess.
2. Copy every number, percentage, amount, date, website and phone number exactly as written.
3. If a part says NOT AVAILABLE, tell the farmer that detail is not in our verified data and give the official website from CONTEXT.
4. Write in {language}, in simple words a farmer can follow. Use short points, one per line, with these headings when relevant: Benefits, Who can apply, How to apply, Documents needed.
5. Answer only what was asked (focus: {aspect}). Do not give opinions or advice."""


@lru_cache
def _scheme_chain():
    from langchain_groq import ChatGroq

    s = get_settings()
    llm = ChatGroq(api_key=s.groq_api_key, model=s.groq_model, temperature=0, max_tokens=700)
    prompt = ChatPromptTemplate.from_messages([("system", SCHEME_SYSTEM), ("human", HUMAN)])
    return prompt | llm | StrOutputParser()


def generate_scheme_answer(question: str, context: str, lang: Lang, aspect: str) -> str:
    return _scheme_chain().invoke(
        {"language": LANG_NAME[lang], "aspect": aspect, "context": context, "question": question}
    ).strip()
