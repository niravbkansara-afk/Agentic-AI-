# Day 6: MCP (Model Context Protocol)

## What MCP is

MCP is an open standard for connecting AI applications to tools and data. Before MCP, every app had to wire every tool in its own way: 3 apps and 3 tools meant 9 custom integrations. With MCP a tool is built once as an MCP server, and any MCP client (Claude Desktop, an IDE, my own Python agent) can use it. People compare it to USB-C for AI tools.

## Server and client

The MCP server owns the tools and offers them on a menu: each tool has a name, a description and an input schema. The MCP client connects, lists the tools (list_tools), shows them to its LLM, and calls a tool (call_tool) when the LLM asks for it. The server does the work and returns the result; the client's LLM writes the final answer. In my Day 6 project the server was mcp_server.py offering search_notes and list_documents over my RAG index, and the client was agent.py using Groq.

## Transports

stdio: the client starts the server as a small background program on the same computer and they talk through standard input and output. That is why an MCP server must never print to stdout; logs go to stderr. Streamable HTTP: the server runs as a web service and clients connect over the network.

## Designing good MCP tools

Give each tool a clear name and a description that says when to use it. Validate inputs with limits (for example top_k from 1 to 8) and return a polite ToolError instead of crashing. Mark read-only tools with read_only_hint. Return structured outputs (typed fields) so the client gets clean JSON. Keep tools small: one job each.

## Lesson from my project

My agent first answered "Canberra" from its own memory instead of calling the tool. A prompt is a request, not a rule: I made the system prompt strict (always search first, answer only from passages, otherwise say "My notes don't cover that"), and I had to restart the program because a running program keeps the old code.
