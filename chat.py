"""
chat.py — talk to the production assistant in the terminal.

  python chat.py                     # session "default" (memory is saved and reloaded)
  python chat.py --session nk        # another person / another memory file
  python chat.py --new               # start with empty memory

Commands inside the chat:  /memory  (show what it remembers)   /clear  (forget)   exit
"""

import argparse
import logging

import observability
from assistant import StudyAssistant
from rag import config

logging.getLogger("rag").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", default="default")
    parser.add_argument("--new", action="store_true", help="start with empty memory")
    args = parser.parse_args()

    bot = StudyAssistant(args.session)
    if args.new:
        bot.memory.clear()
    print(f"Study assistant · session '{bot.memory.session_id}' · LangSmith tracing: "
          f"{'ON (project ' + __import__('os').getenv('LANGSMITH_PROJECT', 'default') + ')' if config.LANGSMITH_ENABLED else 'OFF'}")
    if bot.memory.has_history():
        print(f"(remembered from last time: {len(bot.memory.turns)} recent turns"
              f"{' + a summary' if bot.memory.summary else ''})")
    print("Type /memory, /clear or exit.\n")

    try:
        while True:
            q = input("You: ").strip()
            if q.lower() in ("exit", "quit"):
                break
            if q == "/memory":
                print(f"\n[summary] {bot.memory.summary or '(empty)'}")
                for i, t in enumerate(bot.memory.turns, 1):
                    print(f"[turn {i}] {t['user']}")
                print(f"[limits] {bot.memory.stats()}\n")
                continue
            if q == "/clear":
                bot.memory.clear()
                print("(memory cleared)\n")
                continue
            turn = bot.ask(q)
            print(f"\nBot: {turn.answer}")
            if turn.sources:
                print("Sources: " + " · ".join(turn.sources))
            extra = f" · searched as: {turn.standalone!r}" if turn.standalone and turn.standalone != turn.question else ""
            print(f"[{turn.status}] {turn.latency_ms} ms · {turn.tokens} tokens · {turn.llm_calls} LLM calls{extra}")
            if turn.reason:
                print(f"[security/info] {turn.reason}")
            if turn.dropped_chunks:
                print(f"[security] dropped suspicious chunk(s): {turn.dropped_chunks}")
            if turn.memory_note:
                print(f"[memory] {turn.memory_note}")
            print()
    finally:
        observability.flush()


if __name__ == "__main__":
    main()
