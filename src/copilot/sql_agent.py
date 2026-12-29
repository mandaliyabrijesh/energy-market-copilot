"""Baseline Text-to-SQL agent: the schema as plain text, one tool, a short loop.

Day 4 improves the prompt; this version is the baseline the improvements are measured against.
"""

import json
import time
from dataclasses import dataclass, field

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

from copilot.db import schema_text
from copilot.llm import build_chat_model
from copilot.tools import run_sql
from copilot.trace import log_event, new_run_id

MAX_TOOL_ROUNDS = 3

SYSTEM_PROMPT = (
    "You answer questions about the German electricity market with DuckDB SQL. "
    "Always call run_sql to get numbers; never guess them. Send one SELECT per call. "
    "After the result, answer in one or two sentences with the numbers and units.\n"
)


@dataclass
class SqlAnswer:
    question: str
    answer: str = ""
    sql: str | None = None  # last query that ran without an error
    sql_attempts: list[str] = field(default_factory=list)
    tool_calls: int = 0
    llm_calls: int = 0
    latency_s: float = 0.0
    error: str | None = None


def build_llm(provider: str | None = None, model: str | None = None):
    """The chat model (Ollama or Groq, see .env) with run_sql bound as a tool."""
    return build_chat_model(provider, model).bind_tools([run_sql])


def ask(question: str, llm=None, system_prompt: str = SYSTEM_PROMPT) -> SqlAnswer:
    """Answer one question; the LLM may call run_sql up to MAX_TOOL_ROUNDS times."""
    llm = llm or build_llm()
    result = SqlAnswer(question=question)
    run_id = new_run_id()
    start = time.perf_counter()
    messages = [SystemMessage(system_prompt + schema_text()), HumanMessage(question)]
    log_event(run_id, "question", question=question, model=getattr(llm, "model_name", None) or _model_of(llm))
    try:
        for _ in range(MAX_TOOL_ROUNDS + 1):
            call_start = time.perf_counter()
            ai = llm.invoke(messages)
            result.llm_calls += 1
            usage = getattr(ai, "usage_metadata", None) or {}
            log_event(
                run_id,
                f"llm_call_{result.llm_calls}",
                seconds=round(time.perf_counter() - call_start, 2),
                content=ai.content,
                tool_calls=[{"name": c["name"], "args": c["args"]} for c in ai.tool_calls],
                input_tokens=usage.get("input_tokens"),
                output_tokens=usage.get("output_tokens"),
            )
            messages.append(ai)
            if not ai.tool_calls:
                result.answer = ai.content
                break
            for call in ai.tool_calls:
                result.tool_calls += 1
                query = call["args"].get("query", "")
                result.sql_attempts.append(query)
                output = run_sql.invoke({"query": query})
                log_event(run_id, "tool_result", tool=call["name"], query=query, output=output)
                if not output.startswith("ERROR"):
                    result.sql = json.loads(output)["sql"]
                messages.append(ToolMessage(content=output, tool_call_id=call["id"]))
        else:
            result.error = "stopped after the tool-call limit"
    except Exception as err:  # noqa: BLE001 - one failing question must not stop the evaluation
        result.error = f"{type(err).__name__}: {err}"
    result.latency_s = round(time.perf_counter() - start, 2)
    log_event(run_id, "done", answer=result.answer, sql=result.sql, error=result.error,
              llm_calls=result.llm_calls, tool_calls=result.tool_calls, seconds=result.latency_s)
    return result


def _model_of(llm) -> str | None:
    bound = getattr(llm, "bound", None)  # bind_tools() wraps the model
    return getattr(bound, "model_name", None) or getattr(bound, "model", None)
