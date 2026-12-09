"""
check_server.py — test the MCP server WITHOUT any AI.

This is the simplest possible MCP client. It:
  1. starts mcp_server.py and connects to it      (the "plug goes into the socket")
  2. DISCOVERS the tools: names, descriptions, inputs
  3. CALLS each tool once and prints the result
  4. sends one BAD call, to show the helpful error message

Run:  python check_server.py
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parent
SERVER = StdioServerParameters(
    command=sys.executable,                      # the same Python (from the venv) runs the server
    args=[str(ROOT / "mcp_server.py")],
    cwd=str(ROOT),
    env=dict(os.environ),
)


def text_of(result) -> str:
    return "\n".join(c.text for c in result.content if getattr(c, "type", "") == "text")


async def main():
    async with Client(SERVER) as client:
        info = client.server_info
        print(f"\n1) CONNECTED to MCP server: {info.name if info else '?'}")

        listing = await client.list_tools()
        print(f"\n2) DISCOVERED {len(listing.tools)} tools:")
        for tool in listing.tools:
            print(f"\n   - {tool.name}")
            print(f"     {(tool.description or '').strip().splitlines()[0]}")
            for name, spec in tool.input_schema.get("properties", {}).items():
                required = name in tool.input_schema.get("required", [])
                print(f"       input '{name}' ({spec.get('type', 'see schema')}{', required' if required else ''})")

        print("\n3) CALLING list_documents()")
        result = await client.call_tool("list_documents", {})
        print(json.dumps(result.structured_content, indent=2))

        question = "What does RRF stand for?"
        print(f"\n   CALLING search_notes(query={question!r}, top_k=2)")
        result = await client.call_tool("search_notes", {"query": question, "top_k": 2})
        data = result.structured_content or {}
        for p in data.get("passages", []):
            print(f"\n   [{p['rank']}] {p['source']} > {p['section']}  (score {p['score']})")
            print("   " + p["text"][:220].replace("\n", " ") + "...")
        print(f"\n   note: {data.get('note')}")

        print("\n4) A BAD CALL on purpose: search_notes(query='RAG', top_k=50)")
        result = await client.call_tool("search_notes", {"query": "RAG", "top_k": 50})
        print(f"   is_error = {result.is_error}")
        print(f"   message  = {text_of(result)[:300]}")

    print("\nServer works: a client can discover and call its tools.\n")


if __name__ == "__main__":
    asyncio.run(main())
