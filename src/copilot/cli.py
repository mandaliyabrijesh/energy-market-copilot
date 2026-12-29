"""Ask the Copilot from the terminal.

  uv run copilot "What was the average price in June 2026?"
  uv run copilot                      # interactive: type questions, empty line to quit
  uv run copilot --provider ollama "..."
"""

import argparse
import json

from copilot.config import settings
from copilot.db import run_query
from copilot.sql_agent import ask, build_llm

MAX_ROWS_SHOWN = 10


def show(question: str, llm) -> None:
    result = ask(question, llm)
    print(f"\n{result.answer or '(no answer)'}\n")
    if result.sql:
        print(f"SQL used:\n  {result.sql}\n")
        columns, rows = run_query(result.sql)
        print("  " + " | ".join(columns))
        for row in rows[:MAX_ROWS_SHOWN]:
            print("  " + " | ".join(_fmt(v) for v in row))
        if len(rows) > MAX_ROWS_SHOWN:
            print(f"  ... {len(rows) - MAX_ROWS_SHOWN} more rows")
    if result.error:
        print(f"Error: {result.error}")
    print(f"\n[{result.tool_calls} tool call(s), {result.llm_calls} LLM call(s), {result.latency_s} s]")


def _fmt(value) -> str:
    return f"{value:,.2f}" if isinstance(value, float) else str(value)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask questions about the German power market.")
    parser.add_argument("question", nargs="*", help="leave out for interactive mode")
    parser.add_argument("--provider", choices=["ollama", "groq"], default=settings.llm_provider)
    parser.add_argument("--model", default=None)
    parser.add_argument("--json", action="store_true", help="print the full result as JSON")
    args = parser.parse_args()

    llm = build_llm(args.provider, args.model)

    if args.question:
        question = " ".join(args.question)
        if args.json:
            print(json.dumps(ask(question, llm).__dict__, indent=2, default=str))
        else:
            show(question, llm)
        return

    print("Energy Market Copilot - ask a question (empty line to quit)")
    while question := input("\n> ").strip():
        show(question, llm)
