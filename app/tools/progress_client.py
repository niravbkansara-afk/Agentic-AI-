"""
progress_client.py — the MCP CLIENT side: how the coach talks to the progress server.

call_tool("get_weak_areas", {"user": "nk"}) starts the server (stdio), calls the tool, returns JSON.
If MCP fails (server can't start, timeout...), it FALLS BACK to the same store directly,
logs it, and the interview carries on. Every call is traced as a "tool" run.
"""

import asyncio
import os
import time

from app import config
from app.observability import _client, log_event, traceable
from app.tools import progress_store as store

TIMEOUT_S = 20


class ToolRejected(RuntimeError):
    """The server refused the call (bad input). This must NOT trigger the fallback."""


async def _call(name: str, args: dict) -> dict:
    from mcp import Client, StdioServerParameters
    params = StdioServerParameters(command=config.MCP_SERVER_CMD[0], args=config.MCP_SERVER_CMD[1:],
                                   cwd=str(config.PROJECT_ROOT), env=dict(os.environ))
    async with Client(params) as client:
        result = await client.call_tool(name, args)
    if result.is_error:                        # raised OUTSIDE the connection, so it is not wrapped
        text = " ".join(getattr(c, "text", "") for c in (result.content or []))
        raise ToolRejected(text[:300])
    return result.structured_content or {}


def _fallback(name: str, args: dict) -> dict:
    if name == "save_attempt":
        return store.save_attempt(**{"gaps": [], **args})
    if name == "get_weak_areas":
        return {"user": args["user"], "weak_areas": store.weak_areas(args["user"], args.get("limit", 5)), "note": "fallback"}
    if name == "get_history":
        return {"user": args["user"], "attempts": store.history(args["user"], args.get("limit", 10))}
    raise ValueError(f"unknown tool {name}")


@traceable(run_type="tool", name="mcp_progress_tool", client=_client)
def call_tool(name: str, args: dict) -> dict:
    start = time.perf_counter()
    try:
        out = asyncio.run(asyncio.wait_for(_call(name, args), TIMEOUT_S))
        via = "mcp"
    except ToolRejected:                                     # the server said NO: respect it
        log_event("tool_call", tool=name, via="mcp", ok=False, latency_ms=round((time.perf_counter() - start) * 1000))
        raise
    except Exception as e:                                   # FALLBACK: same data, direct access
        config.log.warning("MCP %s failed (%s): using the local store instead", name, type(e).__name__)
        out, via = _fallback(name, args), f"fallback ({type(e).__name__})"
    log_event("tool_call", tool=name, via=via, latency_ms=round((time.perf_counter() - start) * 1000))
    return {**out, "_via": via}
