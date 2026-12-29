"""Simple trace log: every step of every question as one JSON line in logs/agent.jsonl.

Watch it live in a second terminal:   tail -f logs/agent.jsonl
Read one question nicely:             uv run python scripts/show_trace.py
"""

import datetime as dt
import json
import uuid
from pathlib import Path

LOG_FILE = Path("logs/agent.jsonl")
MAX_TEXT = 2000  # long tool results are cut so the log stays readable


def new_run_id() -> str:
    return uuid.uuid4().hex[:8]


def log_event(run_id: str, step: str, **data) -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    for key, value in data.items():
        if isinstance(value, str) and len(value) > MAX_TEXT:
            data[key] = value[:MAX_TEXT] + f"... [{len(value) - MAX_TEXT} more characters]"
    event = {"time": dt.datetime.now().isoformat(timespec="milliseconds"), "run": run_id, "step": step, **data}
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, default=str, ensure_ascii=False) + "\n")
