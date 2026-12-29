import hashlib

import duckdb

from copilot.retrieval import EMBED_DIM, chunk_text, embed_chunks, search


def fake_embed(texts):
    """Deterministic bag-of-words vectors, so tests need no Ollama."""
    vectors = []
    for text in texts:
        vec = [0.0] * EMBED_DIM
        for word in text.lower().replace(":", " ").split():
            vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % EMBED_DIM] += 1.0
        vectors.append(vec)
    return vectors


def test_chunks_respect_size_and_overlap():
    text = "\n".join(" ".join(f"w{p}_{i}" for i in range(120)) for p in range(6))  # 720 words
    chunks = chunk_text(text, max_words=300, overlap=50)
    assert all(len(c.split()) <= 300 for c in chunks)
    assert len(chunks) >= 3
    assert chunks[0].split()[-50:] == chunks[1].split()[:50]


def test_short_text_is_one_chunk():
    assert chunk_text("Negative prices occur when supply exceeds demand.") == [
        "Negative prices occur when supply exceeds demand."
    ]


def test_search_finds_the_matching_chunk(tmp_path):
    db = tmp_path / "docs.duckdb"
    texts = ["negative prices happen when wind and solar exceed demand",
             "redispatch means grid operators change plant output to relieve congestion",
             "the merit order ranks power plants by marginal cost"]
    vectors = embed_chunks(texts, fake_embed)
    con = duckdb.connect(str(db))
    con.execute(f"CREATE TABLE chunks (chunk_id VARCHAR, doc_id VARCHAR, title VARCHAR, url VARCHAR, "
                f"chunk_index INTEGER, text VARCHAR, embedding FLOAT[{EMBED_DIM}])")
    for i, (t, v) in enumerate(zip(texts, vectors)):
        con.execute("INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?, ?)", [f"d{i}#0", f"d{i}", f"T{i}", "u", 0, t, v])
    con.close()
    hits = search("why are prices negative when wind and solar are high", k=2, embed=fake_embed, db=db)
    assert hits[0].doc_id == "d0"
    assert len(hits) == 2


def test_title_is_prepended_for_embedding():
    seen = []
    embed_chunks(["some text"], lambda texts: seen.extend(texts) or [[0.0] * EMBED_DIM], title="Re-dispatch costs")
    assert seen == ["search_document: Re-dispatch costs\nsome text"]
