from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_ollama import ChatOllama

from copilot.config import settings
from copilot.db import connect, schema_text


@tool
def run_sql(query: str) -> str:
    """Run one read-only DuckDB SQL query and return up to 20 rows."""
    with connect() as con:
        rel = con.sql(query)
        cols, rows = rel.columns, rel.limit(20).fetchall()
    return str([dict(zip(cols, row)) for row in rows])


QUESTION = "How many hours of data are in hourly_market, and what is the first and last hour?"

llm = ChatOllama(model=settings.llm_model, base_url=settings.ollama_base_url, temperature=0, reasoning=False)
llm_with_tools = llm.bind_tools([run_sql])

messages = [
    SystemMessage(
        "You answer questions about the German power market using DuckDB SQL. "
        "Always call run_sql to get numbers; never guess them.\n" + schema_text()
    ),
    HumanMessage(QUESTION),
]

ai = llm_with_tools.invoke(messages)
messages.append(ai)
print("Tool calls:", ai.tool_calls)

for call in ai.tool_calls:
    result = run_sql.invoke(call["args"])
    print("SQL result:", result)
    messages.append(ToolMessage(content=result, tool_call_id=call["id"]))

final = llm_with_tools.invoke(messages)
print("\nAnswer:", final.content)