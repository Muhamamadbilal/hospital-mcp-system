"""Agentic client: connects to the hospital MCP server over stdio and lets a local LLM
(served by Ollama) decide which tools to call.

Loop: user question -> LLM (with the role's tool list) -> tool calls via MCP -> results back
to the LLM -> ... -> final answer. Every tool call is recorded for the UI and for evaluation.
"""
import asyncio
import os
import sys
import time
from datetime import date
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

MODEL = os.environ.get("OLLAMA_MODEL", "llama3.1")  # needs a tool-calling model: llama3.1, qwen2.5, ...
MAX_STEPS = 6
SERVER_SCRIPT = Path(__file__).parent / "mcp_server.py"

SYSTEM_PROMPT = """You are the AI assistant of City Care Hospital, Lahore.
You are talking to a {role} (user ID: {user_id}). Today is {today} ({weekday}).
Use the available tools to answer questions about doctors, patients, appointments and the hospital.
Rules:
- Always get facts from tools. Never invent IDs, fees, slots or medical details.
- Patient IDs look like 'pat102', doctor IDs like 'doc3'. Convert dates like 'tomorrow' to YYYY-MM-DD.
- If a tool returns an error or 'Access denied', tell the user plainly and do not try to work around it.
- Keep answers short and clear."""


def _ollama_chat(messages, tools):
    import ollama
    response = ollama.chat(model=MODEL, messages=messages, tools=tools, options={"temperature": 0})
    msg = response.message
    calls = [{"name": c.function.name, "arguments": dict(c.function.arguments or {})}
             for c in (msg.tool_calls or [])]
    return msg.content or "", calls


def _to_llm_tool(tool) -> dict:
    return {"type": "function", "function": {
        "name": tool.name, "description": tool.description or "", "parameters": getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None)}}


def _result_text(result) -> str:
    parts = [getattr(c, "text", "") for c in getattr(result, "content", []) or []]
    return "\n".join(p for p in parts if p) or str(result)


async def run_agent(question: str, role: str, user_id: str, history: list | None = None, llm=None) -> dict:
    """Answer one question. `history` is a list of {"role", "content"} chat turns.
    `llm` can be swapped for testing; it takes (messages, tools) and returns (text, tool_calls)."""
    llm = llm or _ollama_chat
    started = time.perf_counter()
    params = StdioServerParameters(
        command=sys.executable, args=[str(SERVER_SCRIPT)],
        env={**os.environ, "HOSPITAL_ROLE": role, "HOSPITAL_USER_ID": user_id})

    tool_log = []
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = [_to_llm_tool(t) for t in (await session.list_tools()).tools]

            today = date.today()
            messages = [{"role": "system", "content": SYSTEM_PROMPT.format(
                role=role, user_id=user_id, today=today.isoformat(), weekday=today.strftime("%A"))}]
            messages += (history or [])[-8:]
            messages.append({"role": "user", "content": question})

            answer = ""
            for _ in range(MAX_STEPS):
                text, calls = await asyncio.to_thread(llm, messages, tools)
                if not calls:
                    answer = text
                    break
                messages.append({"role": "assistant", "content": text, "tool_calls": [
                    {"function": {"name": c["name"], "arguments": c["arguments"]}} for c in calls]})
                for call in calls:
                    result = await session.call_tool(call["name"], call["arguments"])
                    output = _result_text(result)
                    tool_log.append({"tool": call["name"], "arguments": call["arguments"], "result": output})
                    messages.append({"role": "tool", "tool_name": call["name"], "content": output})
            else:
                answer = "I could not complete this request in the allowed number of steps."

    return {"answer": answer, "tool_calls": tool_log, "latency_s": round(time.perf_counter() - started, 2)}


def ask(question: str, role: str, user_id: str, history: list | None = None) -> dict:
    """Synchronous wrapper, used by the Streamlit app."""
    return asyncio.run(run_agent(question, role, user_id, history))


if __name__ == "__main__":
    # Quick manual test:  python agent.py Doctor doc3 "show me my patients"
    role, uid, q = sys.argv[1], sys.argv[2], " ".join(sys.argv[3:])
    out = ask(q, role, uid)
    for c in out["tool_calls"]:
        print(f"[tool] {c['tool']}({c['arguments']})")
    print(f"\n{out['answer']}\n\n({out['latency_s']} s)")
