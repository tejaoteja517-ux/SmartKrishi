"""Multilingual sentence embeddings (Hugging Face) through LangChain.

paraphrase-multilingual-MiniLM-L12-v2 produces 384-d vectors, supports Kannada,
and matches the vector(384) column in supabase/schema.sql. The model is loaded
lazily on first use so unit tests and the admin UI start instantly.
"""

from functools import lru_cache

from ..config import get_settings


@lru_cache
def _model():
    from langchain_huggingface import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(
        model_name=get_settings().embedding_model,
        encode_kwargs={"normalize_embeddings": True},  # cosine == dot product
    )


def embed_query(text: str) -> list[float]:
    return _model().embed_query(text)


def embed_documents(texts: list[str]) -> list[list[float]]:
    return _model().embed_documents(texts)
