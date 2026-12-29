"""Document search: chunking, embeddings and cosine-similarity search in DuckDB.

The chunks and their embeddings live in data/docs.duckdb (built by scripts/ingest_docs.py).
nomic-embed-text expects task prefixes: "search_document: " for chunks, "search_query: " for questions.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import duckdb

from copilot.config import settings

DOCS_DB = Path("data/docs.duckdb")
EMBED_DIM = 768
CHUNK_WORDS = 300
OVERLAP_WORDS = 50
TOP_K = 5

Embedder = Callable[[Sequence[str]], list[list[float]]]


@dataclass
class Hit:
    doc_id: str
    title: str
    url: str
    chunk_index: int
    text: str
    score: float


def chunk_text(text: str, max_words: int = CHUNK_WORDS, overlap: int = OVERLAP_WORDS) -> list[str]:
    """Split by paragraphs into chunks of about max_words, repeating `overlap` words between chunks."""
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    chunks: list[str] = []
    current: list[str] = []
    for para in paragraphs:
        words = para.split()
        if current and len(current) + len(words) > max_words:
            chunks.append(" ".join(current))
            current = current[-overlap:] if overlap else []
        current.extend(words)
        while len(current) > max_words:  # a single very long paragraph
            chunks.append(" ".join(current[:max_words]))
            current = current[max_words - overlap:]
    if current and (not chunks or len(current) > overlap):
        chunks.append(" ".join(current))
    return chunks


def ollama_embedder() -> Embedder:
    from langchain_ollama import OllamaEmbeddings

    model = OllamaEmbeddings(model=settings.embed_model, base_url=settings.ollama_base_url)
    return model.embed_documents


def embed_chunks(texts: Sequence[str], embed: Embedder, title: str | None = None) -> list[list[float]]:
    """Embed chunks; with a title, each chunk is embedded as "title + chunk" (a contextual chunk header)."""
    header = f"{title}\n" if title else ""
    return embed([f"search_document: {header}{t}" for t in texts])


def embed_query(question: str, embed: Embedder) -> list[float]:
    return embed([f"search_query: {question}"])[0]


def search(question: str, k: int = TOP_K, embed: Embedder | None = None, db: Path = DOCS_DB) -> list[Hit]:
    """Top-k chunks by cosine similarity to the question."""
    vector = embed_query(question, embed or ollama_embedder())
    con = duckdb.connect(str(db), read_only=True, config={"enable_external_access": False})
    try:
        rows = con.execute(
            f"""
            SELECT doc_id, title, url, chunk_index, text,
                   array_cosine_similarity(embedding, ?::FLOAT[{EMBED_DIM}]) AS score
            FROM chunks
            ORDER BY score DESC
            LIMIT ?
            """,
            [vector, k],
        ).fetchall()
    finally:
        con.close()
    return [Hit(*row) for row in rows]
