"""
agent.py — Day 6: a Groq agent that uses tools from the MCP server.

Like my Day 3 agent (think -> act -> observe, in a loop), with ONE big difference:
the tools are NOT written in this file. The agent DISCOVERS them from the MCP
server at start-up and calls them through MCP. Swap the server, and the same agent
gets different tools, without changing a line here.

Run:
  python agent.py                                   # chat: type questions, 'exit' to stop
  python agent.py "What constant does RRF use?"     # one question
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq
from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
MAX_STEPS = 5   # safety rule from Day 3: never loop forever

SERVER = StdioServerParameters(
    command=sys.executable,
    args=[str(ROOT / "mcp_server.py")],
    cwd=str(ROOT),
    env=dict(os.environ),
)

SYSTEM_PROMPT = """You are NK's study assistant. You ONLY answer from NK's Agentic AI training notes (Days 1 to 5).
Rules:
1. For EVERY question (except greetings), FIRST call the search_notes tool. Never answer from your own memory.
2. Answer ONLY from the passages the tool returns. Cite each fact like this: [day4_rag_basics.md > Vector databases].
3. If the tool returns no passages, or they do not contain the answer, reply exactly: "My notes don't cover that."
   Do this even if you know the answer from general knowledge.
4. For greetings or thanks, reply briefly without tools.
5. Keep answers short and in simple English."""


def to_groq_tool(tool) -> dict:
    """An MCP tool description, rewritten in the format Groq's API expects."""
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description or "",
            "parameters": tool.input_schema,
        },
    }


def result_text(result) -> str:
    """What the tool sent back, as text for the LLM."""
    if result.structured_content is not None:
        text = json.dumps(result.structured_content, ensure_ascii=False)
    else:
        text = "\n".join(c.text for c in result.content if getattr(c, "type", "") == "text")
    return ("TOOL ERROR: " + text) if result.is_error else text


async def answer(question: str, mcp_client: Client, groq: Groq, tools: list[dict]) -> str:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": question}]

    for step in range(1, MAX_STEPS + 1):
        # THINK: the model decides to answer or to call a tool
        response = groq.chat.completions.create(
            model=MODEL, messages=messages, tools=tools, tool_choice="auto", temperature=0.2, max_tokens=1500)
        msg = response.choices[0].message

        if not msg.tool_calls:                      # no tool needed: final answer
            print(f"   [step {step}] answer ready")
            return msg.content or ""

        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [{"id": tc.id, "type": "function",
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                           for tc in msg.tool_calls],
        })

        for tc in msg.tool_calls:
            # ACT: call the tool on the MCP server
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = None
            if args is None:
                output = "TOOL ERROR: the arguments were not valid JSON. Send a JSON object."
            else:
                print(f"   [step {step}] calls {tc.function.name}({json.dumps(args, ensure_ascii=False)})")
                result = await mcp_client.call_tool(tc.function.name, args)
                output = result_text(result)
                # OBSERVE: show a short summary of what came back
                if result.is_error:
                    print(f"            -> error: {output[:160]}")
                elif isinstance(result.structured_content, dict) and "passages" in result.structured_content:
                    ps = result.structured_content["passages"]
                    top = f"{ps[0]['source']} > {ps[0]['section']}" if ps else "nothing found"
                    print(f"            -> {len(ps)} passages, top: {top}")
                else:
                    print(f"            -> {output[:120]}")
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": output})

    return "Stopped: too many steps."


async def main():
    if not os.getenv("GROQ_API_KEY"):
        sys.exit("GROQ_API_KEY is missing. Copy .env.example to .env and add your keys.")
    groq = Groq(api_key=os.environ["GROQ_API_KEY"])

    async with Client(SERVER) as mcp_client:
        listing = await mcp_client.list_tools()          # DISCOVERY
        tools = [to_groq_tool(t) for t in listing.tools]
        print(f"\nConnected to MCP server. Discovered tools: {', '.join(t.name for t in listing.tools)}")

        if len(sys.argv) > 1:
            question = " ".join(sys.argv[1:])
            print(f"\nYou: {question}")
            print(f"\nAgent: {await answer(question, mcp_client, groq, tools)}\n")
            return

        print("Ask about your training notes. Type 'exit' to stop.\n")
        while True:
            question = input("You: ").strip()
            if question.lower() in ("exit", "quit", ""):
                break
            print(f"\nAgent: {await answer(question, mcp_client, groq, tools)}\n")


if __name__ == "__main__":
    asyncio.run(main())
