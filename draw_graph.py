"""
draw_graph.py — let LangGraph draw the diagram FROM THE CODE.

The diagram is generated from the compiled graph itself, so it can never
disagree with the code. Writes docs/workflow_graph.md (GitHub draws it).

  python draw_graph.py
"""

from rag import config
from workflow import build_graph

mermaid = build_graph().get_graph().draw_mermaid()
path = config.PROJECT_ROOT / "docs" / "workflow_graph.md"
path.write_text(
    "# Workflow graph (generated from the code)\n\n"
    "Made by `python draw_graph.py` from the compiled LangGraph. "
    "Solid arrows always happen; dotted arrows are decisions, labelled with the decision's name.\n\n"
    f"```mermaid\n{mermaid}\n```\n",
    encoding="utf-8",
)
print(mermaid)
print(f"Saved to {path}")
