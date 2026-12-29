"""Chunk the downloaded documents, embed them with Ollama and store them in data/docs.duckdb.

Needs the Ollama app running with nomic-embed-text pulled. Rebuilds the table every time.
  uv run python scripts/ingest_docs.py              # title + chunk embedded (default)
  uv run python scripts/ingest_docs.py --no-title   # chunk only (the baseline)
"""

import argparse
import csv
import time
from pathlib import Path

import duckdb

from copilot.retrieval import DOCS_DB, EMBED_DIM, chunk_text, embed_chunks, ollama_embedder

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "docs_corpus" / "sources.csv"
RAW = ROOT / "docs_corpus" / "raw"
BATCH = 16


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-title", action="store_true", help="embed chunks without the document title (baseline)")
    args = parser.parse_args()
    with SOURCES.open(encoding="utf-8") as f:
        sources = {row["doc_id"]: row for row in csv.DictReader(f)}
    embed = ollama_embedder()

    rows = []
    for doc_id, src in sources.items():
        path = RAW / f"{doc_id}.txt"
        if not path.exists():
            print(f"missing {doc_id}: run scripts/fetch_docs.py first")
            continue
        chunks = chunk_text(path.read_text(encoding="utf-8"))
        start = time.perf_counter()
        vectors = []
        for i in range(0, len(chunks), BATCH):
            vectors += embed_chunks(chunks[i:i + BATCH], embed, title=None if args.no_title else src["title"])
        print(f"{doc_id}: {len(chunks)} chunks embedded in {time.perf_counter() - start:.1f} s")
        rows += [(f"{doc_id}#{i}", doc_id, src["title"], src["url"], i, text, vec)
                 for i, (text, vec) in enumerate(zip(chunks, vectors))]

    DOCS_DB.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DOCS_DB))
    con.execute("DROP TABLE IF EXISTS chunks")
    con.execute(
        f"""CREATE TABLE chunks (chunk_id VARCHAR PRIMARY KEY, doc_id VARCHAR, title VARCHAR, url VARCHAR,
            chunk_index INTEGER, text VARCHAR, embedding FLOAT[{EMBED_DIM}])"""
    )
    con.executemany("INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
    n_docs, n_chunks = con.execute("SELECT count(DISTINCT doc_id), count(*) FROM chunks").fetchone()
    con.close()
    print(f"\n{n_chunks} chunks from {n_docs} documents written to {DOCS_DB}")


if __name__ == "__main__":
    main()
