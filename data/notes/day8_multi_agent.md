# Day 8: Multi-agent systems

## Why several agents

One agent with a huge prompt doing everything is hard to control. Splitting the work into specialised agents, each with one clear role, its own tools and a fixed output format, makes each step simpler, testable and replaceable. Example team: Researcher (finds facts with sources) -> Analyst (finds patterns, uses a calculator) -> Writer (explains for the audience) -> Reviewer (checks claims, PASS or FAIL with reasons).

## Agent design: role, tools, output contract

Each agent gets a job description: what it must do, what it must NOT do (the Researcher never gives opinions, the Analyst never invents facts), which tools it may use, and an output contract. An output contract is a fixed format (for example JSON checked with pydantic) that the agent must fill in exactly; if it breaks the contract it gets one more try with the error message, otherwise the system escalates.

## Communication

Agents pass work through one shared state (a case file), so no context is lost. Later agents also receive the original facts, not just the previous agent's summary, so the Reviewer can check claims against the sources. Code can fill in fields the LLM must not invent, such as the source of a fact.

## Coordination patterns

Pipeline: a fixed order of agents, easy to test and explain. Supervisor: a manager agent decides who works next; more flexible, harder to control. Review loop: the Reviewer can send work back to the Writer with reasons. Frameworks: LangGraph, CrewAI, AutoGen.

## Limits

Reliable orchestration needs limits: a maximum number of drafts, a budget of LLM calls per run, a maximum number of tool steps, and retries with a final escalation. An LLM reviewer is not perfect, so code checks (word count, valid citations) act as a second line of defence.
