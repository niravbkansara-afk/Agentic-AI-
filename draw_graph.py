"""
draw_graph.py — LangGraph draws the team diagram FROM THE CODE (proof the diagram matches).
Writes docs/team_graph.md.

  python draw_graph.py
"""

from rag import config
from team import build_team

mermaid = build_team().get_graph().draw_mermaid()
path = config.PROJECT_ROOT / "docs" / "team_graph.md"
path.write_text("# Team graph (generated from the code)\n\nMade by `python draw_graph.py`. "
                "Dotted arrows are decisions, labelled with their names.\n\n"
                f"```mermaid\n{mermaid}\n```\n", encoding="utf-8")
print(mermaid)
print(f"Saved to {path}")
