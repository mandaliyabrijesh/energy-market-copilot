"""Re-score a saved results file with the current metrics, without calling the LLM.

  uv run python eval/rescore.py eval/results/2026-12-29_baseline-groq-qwen3.8-27b.json
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from run_eval import _rate, score, score_answer


def main() -> None:
    path = Path(sys.argv[1])
    data = json.loads(path.read_text())
    for r in data["records"]:
        r["correct"], r["reason"] = score(r, r.get("sql"), r.get("error"))
        r["answer_correct"], r["answer_reason"] = score_answer(r, r.get("answer") or "")
        mark = {True: "PASS", False: "FAIL", None: " n/a"}
        print(f"{r['id']}  exec {mark[r['correct']]}  answer {mark[r['answer_correct']]}  {r['answer_reason']}")
    s = data["summary"]
    s["execution_accuracy"] = round(sum(r["correct"] for r in data["records"]) / len(data["records"]), 3)
    s["answer_accuracy"] = _rate([r["answer_correct"] for r in data["records"]])
    s["answer_scored"] = sum(r["answer_correct"] is not None for r in data["records"])
    path.write_text(json.dumps(data, indent=2, default=str))
    print(json.dumps({k: s[k] for k in ("name", "execution_accuracy", "answer_accuracy", "answer_scored")}, indent=2))


if __name__ == "__main__":
    main()
