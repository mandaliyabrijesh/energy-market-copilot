"""Run the golden set through the agent and score execution accuracy.

Usage (Ollama must be running):
  uv run python eval/run_eval.py --name baseline
  uv run python eval/run_eval.py --name baseline --ids sql-001,sql-007   # a few questions
  uv run python eval/run_eval.py --name check --dry-run                  # harness check, no LLM
"""

import argparse
import datetime as dt
import json
import statistics
from collections import defaultdict
from pathlib import Path

import duckdb

from copilot.answer_check import answer_contains
from copilot.config import settings
from copilot.db import QueryTimeoutError, run_query
from copilot.evaluation import results_match
from copilot.llm import default_model
from copilot.sql_guard import UnsafeQueryError, check_sql

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "eval" / "golden.jsonl"
RESULTS = ROOT / "eval" / "results"


def load_golden(ids: set[str] | None) -> list[dict]:
    rows = [json.loads(line) for line in GOLDEN.read_text().splitlines() if line.strip()]
    return [q for q in rows if not ids or q["id"] in ids]


def score(question: dict, agent_sql: str | None, error: str | None) -> tuple[bool, str]:
    """Execution accuracy: the agent's last SQL result equals the reference result."""
    if agent_sql is None:
        return False, error or "no query ran successfully"
    ref_cols, ref_rows = run_query(check_sql(question["reference_sql"]))
    try:
        got_cols, got_rows = run_query(check_sql(agent_sql))
    except (UnsafeQueryError, QueryTimeoutError, duckdb.Error) as err:
        return False, f"agent SQL failed on re-run: {err}"
    return results_match(ref_cols, ref_rows, got_cols, got_rows, question.get("label_columns", ()))


def score_answer(question: dict, answer: str) -> tuple[bool | None, str]:
    """Answer accuracy: the final answer text contains the reference values."""
    ref_cols, ref_rows = run_query(check_sql(question["reference_sql"]))
    return answer_contains(answer, ref_cols, ref_rows, question.get("label_columns", ()))


def summarize(records: list[dict], args) -> dict:
    by_group = defaultdict(list)
    for r in records:
        by_group[r["group"]].append(r["correct"])
    return {
        "summary": {
            "name": args.name,
            "provider": "none (dry run)" if args.dry_run else args.provider,
            "model": "reference (dry run)" if args.dry_run else args.model,
            "variant": args.variant,
            "run_at": dt.datetime.now().isoformat(timespec="seconds"),
            "questions": len(records),
            "execution_accuracy": round(sum(r["correct"] for r in records) / len(records), 3),
            "answer_accuracy": _rate([r.get("answer_correct") for r in records]),
            "answer_scored": sum(r.get("answer_correct") is not None for r in records),
            "by_group": {g: round(sum(v) / len(v), 3) for g, v in sorted(by_group.items())},
            "median_latency_s": statistics.median(r["latency_s"] for r in records),
            "llm_calls": sum(r.get("llm_calls", 0) for r in records),
        },
        "records": records,
    }


def _rate(values: list) -> float | None:
    scored = [v for v in values if v is not None]
    return round(sum(scored) / len(scored), 3) if scored else None


def save(path: Path, result: dict) -> None:
    path.write_text(json.dumps(result, indent=2, default=str))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True, help="experiment name, used in the results file")
    parser.add_argument("--provider", choices=["ollama", "groq"], default=settings.llm_provider)
    parser.add_argument("--model", default=None, help="defaults to the provider's model from .env")
    parser.add_argument("--ids", default="", help="comma-separated question ids")
    parser.add_argument("--variant", default="examples", choices=["baseline", "semantic", "rules", "examples"],
                        help="prompt variant (see src/copilot/semantic.py)")
    parser.add_argument("--dry-run", action="store_true", help="use the reference SQL as the answer (no LLM)")
    args = parser.parse_args()
    args.model = args.model or default_model(args.provider)

    questions = load_golden({i.strip() for i in args.ids.split(",") if i.strip()} or None)
    if not args.dry_run:
        from copilot.sql_agent import ask, build_llm

        llm = build_llm(args.provider, args.model)

    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"{dt.date.today().isoformat()}_{args.name}.json"
    records: list[dict] = []
    for q in questions:
        if args.dry_run:
            agent = {"sql": q["reference_sql"], "answer": "", "latency_s": 0.0, "error": None, "tool_calls": 0}
        else:
            res = ask(q["question"], llm, variant=args.variant)
            agent = {"sql": res.sql, "answer": res.answer, "latency_s": res.latency_s, "error": res.error,
                     "tool_calls": res.tool_calls, "llm_calls": res.llm_calls, "sql_attempts": res.sql_attempts}
        ok, reason = score(q, agent["sql"], agent["error"])
        answer_ok, answer_reason = (True, "dry run") if args.dry_run else score_answer(q, agent["answer"])
        records.append({**q, **agent, "correct": ok, "reason": reason,
                        "answer_correct": answer_ok, "answer_reason": answer_reason})
        mark = {True: "PASS", False: "FAIL", None: " n/a"}
        print(f"{q['id']}  exec {mark[ok]}  answer {mark[answer_ok]}  {agent['latency_s']:>6.1f}s  "
              f"{reason if not ok else answer_reason}", flush=True)
        save(out, summarize(records, args))  # after every question, so a stopped run keeps its results

    result = summarize(records, args)
    print("\n" + json.dumps(result["summary"], indent=2))
    save(out, result)
    print(f"Saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
