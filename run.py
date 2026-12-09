"""
run.py — ask the workflow a question and watch every step.

  python run.py "What constant does RRF use?"      # one question
  python run.py                                    # chat mode, 'exit' to stop
  python run.py --fail search "What is HNSW?"      # simulate a search outage  -> retries -> escalate
  python run.py --fail llm "What is top-k?"        # simulate an LLM outage    -> fallbacks -> escalate
"""

import argparse
import logging

import faults
from workflow import run

logging.getLogger("rag").setLevel(logging.WARNING)   # keep the screen clean: show only the workflow path


def show(question: str) -> None:
    final = run(question)
    print(f"\nQ: {question}")
    print("Path:")
    for i, line in enumerate(final["log"], 1):
        print(f"  {i:>2}. {line}")
    print(f"Status: {final['status'].upper()}")
    print(f"\nA: {final['answer']}\n")


def main():
    parser = argparse.ArgumentParser(description="Day 7 study-question workflow")
    parser.add_argument("question", nargs="*", help="your question (leave empty for chat mode)")
    parser.add_argument("--fail", action="append", choices=["search", "llm"], default=[],
                        help="simulate a failure to test the error paths")
    args = parser.parse_args()
    faults.enable(*args.fail)
    if args.fail:
        print(f"(simulating failures: {', '.join(args.fail)})")

    if args.question:
        show(" ".join(args.question))
        return
    print("Ask about my training notes. Type 'exit' to stop.")
    while True:
        q = input("\nYou: ").strip()
        if q.lower() in ("", "exit", "quit"):
            break
        show(q)


if __name__ == "__main__":
    main()
