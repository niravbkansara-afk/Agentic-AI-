"""
tools.py — the tools the agents may use.

  rag_search()  -> Researcher's tool: hybrid search over my notes (Day 5)
  calculator()  -> Analyst's tool: safe maths (no eval of random code)
"""

import ast
import operator
import time

import faults
from rag import config
from rag.pipeline import load_bm25, load_index
from rag.retriever import retrieve

SEARCH_TRIES = 3
_index = None


class ToolError(RuntimeError):
    pass


# ----------------------------------------------------------------- RAG search ---
def _get_index():
    global _index
    if _index is None:
        if not config.INDEX_PATH.exists():
            raise ToolError("index not found: run `python ingest.py` first")
        store = load_index()
        _index = (store, load_bm25(store))
    return _index


def rag_search(query: str, top_k: int = 4) -> list[dict]:
    """Hybrid search. Retries 3 times (waits 1s, 2s) before giving up."""
    last = None
    for attempt in range(1, SEARCH_TRIES + 1):
        try:
            if faults.active("search"):
                raise ConnectionError("simulated search outage (--fail search)")
            store, bm25 = _get_index()
            found = retrieve(store, query, top_k, config.MIN_SCORE, mode="hybrid", bm25=bm25)
            return [{"id": r.chunk.id, "source": r.chunk.source, "section": r.chunk.section, "text": r.chunk.text}
                    for r in found]
        except ToolError:
            raise
        except Exception as e:
            last = e
            if attempt < SEARCH_TRIES:
                time.sleep(attempt)
    raise ToolError(f"search failed {SEARCH_TRIES} times: {last}")


# ----------------------------------------------------------------- calculator ---
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Mod: operator.mod}


def _eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        if isinstance(node.op, ast.Pow) and abs(_eval(node.right)) > 10:
            raise ValueError("power too large")
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("only numbers and + - * / % ** ( ) are allowed")


def calculator(expression: str) -> str:
    """Safely work out a maths expression like '(80 - 65) / 65 * 100'."""
    try:
        value = _eval(ast.parse(expression, mode="eval").body)
    except ZeroDivisionError:
        return "error: division by zero"
    except Exception as e:
        return f"error: {e}"
    return str(round(value, 4))


CALCULATOR_SCHEMA = {
    "type": "function",
    "function": {
        "name": "calculator",
        "description": "Work out a maths expression exactly. Use it for EVERY number you compute "
                       "(differences, percentages, ratios). Example: (80 - 65) / 65 * 100",
        "parameters": {
            "type": "object",
            "properties": {"expression": {"type": "string", "description": "numbers and + - * / ( ) only"}},
            "required": ["expression"],
        },
    },
}
