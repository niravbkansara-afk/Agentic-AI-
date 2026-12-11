"""
run.py — give the team a question and watch the work pass from agent to agent.

  python run.py                                         # the default question
  python run.py "What are the trade-offs of chunk size?"
  python run.py --fail draft "..."    # draft 1 made too short on purpose -> Reviewer FAIL -> rewrite
  python run.py --fail search "..."   # search tool down -> retries -> escalate
  python run.py --fail llm "..."      # LLM down -> escalate
"""

import argparse
import logging

import faults
from team import run

DEFAULT_Q = "Is hybrid search worth using instead of basic vector search?"
logging.getLogger("rag").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)


def main():
    parser = argparse.ArgumentParser(description="Day 8 multi-agent team")
    parser.add_argument("question", nargs="*")
    parser.add_argument("--fail", action="append", choices=["search", "llm", "draft"], default=[])
    args = parser.parse_args()
    faults.enable(*args.fail)
    question = " ".join(args.question) or DEFAULT_Q
    if args.fail:
        print(f"(simulating: {', '.join(args.fail)})")
    print(f"\nQUESTION: {question}\n\nWORK LOG:")
    final = run(question)
    for i, line in enumerate(final["log"], 1):
        print(f"  {i:>2}. {line}")
    print("\nHANDOFFS:")
    for h in final.get("handoffs", []):
        print(f"   → {h}")
    print(f"\nSTATUS: {final['status'].upper()}   (LLM calls used: {final.get('llm_calls', 0)})")
    print(f"\n{'=' * 70}\n{final['report']}\n{'=' * 70}")


if __name__ == "__main__":
    main()
