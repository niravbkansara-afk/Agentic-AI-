# Architecture

![Architecture](architecture.png)

## The same diagram as Mermaid (GitHub draws it)

```mermaid
flowchart LR
    Q([Question]) --> R
    subgraph TEAM[" "]
    R["🔎 Researcher<br/>tool: RAG search<br/>out: 5 facts + sources"]
    A["🧮 Analyst<br/>tool: calculator<br/>out: JSON trends / risks / opportunities"]
    W["✍️ Writer<br/>no tools<br/>out: ~200-word summary"]
    V["✅ Reviewer<br/>no tools<br/>out: PASS or FAIL + reasons"]
    end
    R -- facts_ready --> A
    A -- analysis_ready --> W
    W -- draft_ready --> V
    V -- "fail_rewrite<br/>(reasons, max 3 drafts)" --> W
    V -- pass --> P([publish ✅])
    V -- fail_limit_reached --> U([publish_unapproved ⚠️<br/>flag for a human])
    R -- no_data --> N([no_data])
    R -- failed --> E([escalate 🙋])
    A -- failed --> E
    W -- failed --> E
    V -- failed --> E
    S[(Shared state = case file<br/>question · facts · analysis · draft · review · log · handoffs)] -.-> TEAM
    classDef agent fill:#eef2ff,stroke:#4f46e5,stroke-width:2px
    classDef ok fill:#dcfce7,stroke:#16a34a
    classDef bad fill:#fee2e2,stroke:#dc2626
    class R,A,W,V agent
    class P,N ok
    class E,U bad
    style TEAM fill:#fafaff,stroke:#c7d2fe
```

`python draw_graph.py` also writes `docs/team_graph.md`: the graph drawn **by LangGraph from the code**, which proves code and diagram match.

## Coordination: a pipeline with a review loop

The agents work in a fixed order: **Researcher → Analyst → Writer → Reviewer**. The Reviewer can send the draft back to the Writer with reasons. I chose a pipeline over a supervisor because the order of the work never changes here, and a fixed order is easier to test and to explain.

## Communication: one shared case file (the state)

There are no side channels. Every agent reads from and writes to one shared state, so nothing gets lost between agents:

| Field | Written by | Read by |
|---|---|---|
| `question` | user | everyone |
| `facts` (F1–F5 + sources) | Researcher | Analyst, Writer, Reviewer |
| `analysis` (JSON + calculator results) | Analyst | Writer, Reviewer |
| `summary`, `drafts` | Writer | Reviewer |
| `review` (PASS/FAIL + reasons) | Reviewer | Writer (on a rewrite), router |
| `log`, `handoffs` | every agent adds lines | the person running it |

- The Writer and the Reviewer both get the **original facts**, not just the step before. That's how the Reviewer can check every claim against the source.
- Each agent's output must pass its **contract** (`contracts.py`) **before** it is handed over, so a broken output never reaches the next agent.
- Each run's whole case file is saved to `runs/` for checking later.

## Limits (reliable orchestration)

| Limit | Value | What happens when it is hit |
|---|---|---|
| Drafts (1 + rewrites) | 3 | `publish_unapproved`: the last draft is flagged for a human |
| LLM calls per run (budget) | 20 | `escalate` |
| Tries per agent when its contract breaks | 2 | `escalate` |
| Analyst tool-calling steps | 6 | `escalate` |
| Search tool retries | 3 (1s, 2s waits) | `escalate` |
| LangGraph `recursion_limit` | 25 | hard stop (safety net) |

Every path ends at one of 4 end nodes: `publish`, `publish_unapproved`, `no_data`, `escalate`.
