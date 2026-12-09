# Workflow design

## The diagram

![Workflow diagram](workflow_diagram.png)

The same diagram as Mermaid code (GitHub draws it too):

Rectangles are **nodes** (steps). Diamonds are **decisions**. Red arrows are **failure paths**. Every path ends at one of the four green end nodes.

```mermaid
flowchart TD
    S([START]) --> classify[classify<br/>small talk or study?]
    classify --> D1{D1: kind?}
    D1 -- greeting --> small_talk[small_talk]:::endnode
    D1 -- study --> search[search<br/>hybrid RAG, 3 tries inside]

    search --> D2{D2: search ok?}
    D2 -- found --> grade[grade<br/>do passages contain the answer?]
    D2 -- search_failed --> escalate[escalate<br/>save ticket for a human]:::fail

    grade --> D3{D3: relevant?}
    D3 -- relevant --> generate[generate<br/>answer with citations]
    D3 -- "retry_search<br/>(searches < 2)" --> rewrite[rewrite_query<br/>better keywords]
    rewrite --> search
    D3 -- "give_up<br/>(searches = 2)" --> not_covered[not_covered<br/>My notes don't cover that]:::endnode

    generate --> D4{D4: generated?}
    D4 -- ok --> check[check_answer<br/>citations valid?]
    D4 -- "retry<br/>(1st failure)" --> generate
    D4 -- "failed<br/>(2nd failure)" --> escalate

    check --> D5{D5: check result?}
    D5 -- passed --> finish[finish<br/>answer + sources]:::endnode
    D5 -- not_in_notes --> not_covered
    D5 -- "regenerate<br/>(1st time)" --> generate
    D5 -- "failed<br/>(2nd time)" --> escalate

    small_talk --> E([END])
    finish --> E
    not_covered --> E
    escalate --> E

    classDef endnode fill:#d8f3dc,stroke:#2d6a4f
    classDef fail fill:#ffd6d6,stroke:#c1121f
    linkStyle 6,15,20 stroke:#c1121f,stroke-width:2px
```

`python draw_graph.py` also draws the graph **straight from the code** into `docs/workflow_graph.md`, which proves the code and this diagram match.

## State (the shared notebook)

| Field | Meaning | Set by |
|---|---|---|
| `question` | what the user asked | input |
| `kind` | `greeting` / `study` | classify |
| `query` | what we search for (can be rewritten) | classify, rewrite_query |
| `searches`, `generations` | counters that stop the loops | search, generate |
| `passages` | what search found | search |
| `relevant`, `grade_reason` | grader's verdict | grade |
| `answer` | the reply | generate, finish, ... |
| `check_feedback` | why the answer was rejected ("" = ok) | check_answer |
| `error` | last failure message | search, generate |
| `status` | `answered` / `not_covered` / `escalated` / `small_talk` | end nodes |
| `log` | one line per step (the path taken) | every node adds to it |

## Decisions

| # | After node | Router function | Options |
|---|---|---|---|
| D1 | classify | `route_after_classify` | greeting → small_talk, study → search |
| D2 | search | `route_after_search` | found → grade, search_failed → escalate |
| D3 | grade | `route_after_grade` | relevant → generate, retry_search → rewrite_query, give_up → not_covered |
| D4 | generate | `route_after_generate` | ok → check_answer, retry → generate, failed → escalate |
| D5 | check_answer | `route_after_check` | passed → finish, not_in_notes → not_covered, regenerate → generate, failed → escalate |

## Error handling (all three kinds)

| Failure | What happens | Kind |
|---|---|---|
| Search throws an error (no internet, missing index) | tries 3 times inside the node (waits 1s, 2s), then D2 → escalate | **retry → escalate** |
| Passages don't contain the answer | rewrite the query and search again (once), then "not covered" | **retry → fallback** |
| classify LLM fails | use a simple word list instead | **fallback** |
| grade LLM fails | continue (passages exist); check_answer still guards | **fallback** |
| rewrite LLM fails | use plain keywords from the question | **fallback** |
| generate LLM fails | try again once, then escalate | **retry → escalate** |
| Answer has no / wrong citations | regenerate once with the complaint, then escalate | **retry → escalate** |

Nodes **catch** errors and write them into the state. The router reads the state and picks the path. Nothing crashes.

## Why the loops always stop

- `searches` stops the rewrite loop at 2 searches.
- `generations` stops the generate loops at 2 attempts.
- So the longest possible run is about 10 steps.
