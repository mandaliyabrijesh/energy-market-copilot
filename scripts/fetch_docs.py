"""Download the documents in docs_corpus/sources.csv and save their main text.

Raw texts go to docs_corpus/raw/<doc_id>.txt, which is git-ignored: the repo only keeps
titles, URLs and licences. Run on your own machine (it needs internet access):

  uv run python scripts/fetch_docs.py            # fetch missing documents
  uv run python scripts/fetch_docs.py --force    # fetch all again
"""

import csv
import sys
import time
from pathlib import Path

import trafilatura

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "docs_corpus" / "sources.csv"
RAW = ROOT / "docs_corpus" / "raw"


def main() -> None:
    force = "--force" in sys.argv
    RAW.mkdir(parents=True, exist_ok=True)
    with SOURCES.open(encoding="utf-8") as f:
        sources = list(csv.DictReader(f))
    for src in sources:
        out = RAW / f"{src['doc_id']}.txt"
        if out.exists() and not force:
            print(f"skip   {src['doc_id']} (already downloaded)")
            continue
        html = trafilatura.fetch_url(src["url"])
        text = trafilatura.extract(html, include_comments=False, include_tables=True) if html else None
        if not text or len(text) < 500:
            print(f"FAILED {src['doc_id']}: no text extracted from {src['url']}")
            continue
        out.write_text(text, encoding="utf-8")
        print(f"ok     {src['doc_id']}: {len(text.split()):,} words")
        time.sleep(1)  # be polite to the websites


if __name__ == "__main__":
    main()
