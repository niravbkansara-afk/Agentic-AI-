"""
draw_graph.py — LangGraph draws the workflow FROM THE CODE (proof the diagram matches the code).

    python -m app.draw_graph        -> docs/workflow_graph.md
"""

from app import config
from app.workflow import build_graph

mermaid = build_graph().get_graph().draw_mermaid()
path = config.PROJECT_ROOT / "docs" / "workflow_graph.md"
path.write_text("# Workflow graph (generated from the code)\n\nMade by `python -m app.draw_graph`. Dotted arrows "
                "are decisions, labelled with their names.\n\n```mermaid\n" + mermaid + "\n```\n", encoding="utf-8")
print(mermaid)
print(f"Saved to {path}")
