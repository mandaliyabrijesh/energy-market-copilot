"""Score document search on eval/golden_docs.jsonl: hit rate at 5 and MRR. No LLM calls.

  uv run python eval/run_retrieval_eval.py --name baseline
"""

import argparse
import datetime as dt
import json
from pathlib import Path

from copilot.retrieval import TOP_K, ollama_embedder, search

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "eval" / "golden_docs.jsonl"
RESULTS = ROOT / "eval" / "results"


def score(expected: list[str], ranked_docs: list[str]) -> tuple[bool, float]:
    """hit = an expected doc is in the top k; reciprocal rank of the first expected doc (0 if none)."""
    for rank, doc in enumerate(ranked_docs, start=1):
        if doc in expected:
            return True, 1 / rank
    return False, 0.0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--k", type=int, default=TOP_K)
    args = parser.parse_args()

    embed = ollama_embedder()
    records = []
    for line in GOLDEN.read_text().splitlines():
        q = json.loads(line)
        hits = search(q["question"], k=args.k, embed=embed)
        docs = [h.doc_id for h in hits]
        hit, rr = score(q["expected_docs"], docs)
        records.append({**q, "retrieved": docs, "scores": [round(h.score, 3) for h in hits], "hit": hit, "rr": rr})
        print(f"{q['id']}  {'HIT ' if hit else 'MISS'}  rr={rr:.2f}  top: {docs[:3]}")

    summary = {
        "name": args.name,
        "k": args.k,
        "run_at": dt.datetime.now().isoformat(timespec="seconds"),
        "questions": len(records),
        f"hit_rate_at_{args.k}": round(sum(r["hit"] for r in records) / len(records), 3),
        "mrr": round(sum(r["rr"] for r in records) / len(records), 3),
    }
    print("\n" + json.dumps(summary, indent=2))
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"{dt.date.today().isoformat()}_retrieval_{args.name}.json"
    out.write_text(json.dumps({"summary": summary, "records": records}, indent=2))
    print(f"Saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
