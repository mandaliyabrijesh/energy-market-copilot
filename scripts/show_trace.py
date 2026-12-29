"""Print the steps of the last question (or the last N) from logs/agent.jsonl in a readable form.

  uv run python scripts/show_trace.py          # last question
  uv run python scripts/show_trace.py 5        # last 5 questions
"""

import json
import sys
from pathlib import Path

LOG = Path("logs/agent.jsonl")


def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    events = [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines() if line.strip()]
    runs = list(dict.fromkeys(e["run"] for e in events))[-count:]
    for run in runs:
        print("=" * 80)
        for e in (e for e in events if e["run"] == run):
            step = e["step"]
            if step == "question":
                print(f"QUESTION  {e['question']}   (model: {e.get('model')})")
            elif step.startswith("llm_call"):
                tokens = f"{e.get('input_tokens')} in / {e.get('output_tokens')} out tokens"
                print(f"\n{step.upper()}  {e['seconds']} s, {tokens}")
                for call in e["tool_calls"]:
                    print(f"  -> wants {call['name']}: {call['args'].get('query', call['args'])}")
                if e["content"]:
                    print(f"  says: {e['content']}")
            elif step == "tool_result":
                print(f"  <- {e['tool']} returned: {e['output'][:400]}")
            elif step == "done":
                print(f"\nDONE  {e['llm_calls']} LLM calls, {e['tool_calls']} tool calls, {e['seconds']} s"
                      + (f", error: {e['error']}" if e["error"] else ""))


if __name__ == "__main__":
    main()
