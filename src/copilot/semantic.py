"""Build the system prompt from semantic/schema.yaml.

Prompt variants, used for the Day 4 experiments:
  baseline  - table and column names with types only (the Day 3 prompt)
  semantic  - plus table grain, descriptions and column meanings with units
  rules     - plus the rules (Berlin time, share definition, one query per comparison, units ...)
  examples  - plus 5 example questions with their SQL (none of them in the golden set)
"""

from functools import cache
from pathlib import Path

import yaml

from copilot.db import schema_text

SCHEMA_FILE = Path(__file__).resolve().parents[2] / "semantic" / "schema.yaml"
VARIANTS = ("baseline", "semantic", "rules", "examples")

INTRO = (
    "You answer questions about the German electricity market with DuckDB SQL. "
    "Always call run_sql to get numbers; never guess them. Send one SELECT per call. "
    "After the result, answer in one or two sentences with the numbers and units.\n"
)


@cache
def load_semantics() -> dict:
    return yaml.safe_load(SCHEMA_FILE.read_text(encoding="utf-8"))


def describe_tables(sem: dict) -> str:
    lines = []
    for name, table in sem["tables"].items():
        lines.append(f"\nTable {name} ({table['grain']}): {table['description']}")
        for column, meaning in table["columns"].items():
            lines.append(f"  - {column}: {meaning}")
    return "\n".join(lines)


def build_system_prompt(variant: str = "examples") -> str:
    if variant not in VARIANTS:
        raise ValueError(f"Unknown prompt variant {variant!r}; choose from {VARIANTS}")
    if variant == "baseline":
        return INTRO + schema_text()

    sem = load_semantics()
    parts = [INTRO, "Tables:", describe_tables(sem)]
    if variant in ("rules", "examples"):
        parts += ["\nRules:"] + [f"- {rule}" for rule in sem["rules"]]
    if variant == "examples":
        parts.append("\nExamples:")
        for ex in sem["examples"]:
            parts.append(f"Question: {ex['question']}\nSQL: {ex['sql']}")
    return "\n".join(parts)
