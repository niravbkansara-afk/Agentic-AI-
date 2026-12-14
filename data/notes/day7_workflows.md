# Day 7: Multi-step agent workflows (LangGraph)

## Workflow vs free agent

A free agent (Day 3) lets the LLM decide every next step: flexible but hard to predict and test. A workflow draws the steps and arrows in advance, and the LLM works inside each step. Same input, same path: easy to test, explain and debug. Use a workflow when the process is known; use a free agent when the steps cannot be known in advance.

## The four words

State: the shared notebook (a TypedDict) that travels through the graph; every node reads it and returns updates. Node: one step, a Python function with one job. Edge: a fixed arrow to the next node. Conditional edge (decision): a router function reads the state and returns a NAME, and the name maps to the next node.

## LangGraph code

StateGraph(State) creates the graph. add_node("name", function) adds a step. add_edge(START, "first") adds a fixed arrow. add_conditional_edges("grade", router, {"relevant": "generate", "retry": "rewrite"}) adds a decision with named branches. compile() checks the graph and invoke({...}) runs it. get_graph().draw_mermaid() draws the diagram from the code, so the diagram always matches the code.

## Error handling patterns

Retry: try the same step again, ideally with exponential backoff (wait 1s, 2s, 4s). Fallback: a plan B when a step fails, for example a simple rule when the LLM is down. Escalate: hand the case to a human with a ticket when it cannot be solved. Nodes should catch errors, write them into the state, and let a router pick the path, so the program never crashes.

## Every path must end

Loops need counters in the state (for example max 2 searches, max 2 generation attempts) so a loop can never run forever. Every path should reach an end node, and LangGraph also has a recursion_limit as a safety net.
