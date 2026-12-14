# Day 10: End-to-end agentic AI architecture

## The six layers

Interface: chat UI, web app, API or messaging bot. Backend: authentication, input validation, secrets, rate limits and budgets. Orchestration: workflows, agents and teams, with tools via MCP. Knowledge: RAG over documents in a vector database, plus long-term memory. Model: one or more LLMs, hosted or self-hosted, sometimes a big model for reasoning and a small cheap one for simple steps. Operations: evaluation, tracing, logging and guardrails around everything.

## How to build a project

Pick one problem for one user ("It helps X do Y"). Draw the architecture before writing code. Build the thinnest end-to-end version first, then add the AI pieces one at a time (RAG, a tool via MCP, agents and a workflow), then the production pillars (memory, a test set with a score, tracing, guardrails), then polish the README and diagram and rehearse the demo. Working and simple beats ambitious and broken.

## What good looks like

A clear diagram where every layer and agent has a reason to exist. It runs end to end from the README and handles failures. Several concepts used well, with the choices explained. Clean structure with one job per file, no secrets in the repo, and evaluation results included. A demo that shows one success and one handled failure, the evaluation results, and is honest about limits.
