"""
STAGE 6 — LLM response (grounded generation).

The retrieved chunks are pasted into the prompt as numbered excerpts.
The system prompt tells the model three strict rules:
  - answer ONLY from the excerpts (grounded, no outside knowledge)
  - cite the excerpt numbers, like [1] or [2]
  - if the excerpts don't contain the answer, say "I don't know..."
"""

from dataclasses import dataclass

from groq import Groq

from rag import config
from rag.retriever import RetrievedChunk

IDK_ANSWER = "I don't know based on the provided documents."

SYSTEM_PROMPT = f"""You are a study assistant. You answer questions using ONLY the numbered context excerpts given in the user message.

Rules:
1. Use only facts that appear in the excerpts. Never use outside knowledge, even if you know the answer.
2. After every fact, cite the excerpt it came from in square brackets, for example [1] or [2].
3. If the excerpts do not contain the answer, reply with exactly: "{IDK_ANSWER}"
4. Keep the answer short, clear and in simple English."""


@dataclass
class GeneratedAnswer:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    error: str | None = None


def build_user_prompt(question: str, retrieved: list[RetrievedChunk]) -> str:
    excerpts = "\n\n".join(
        f"[{r.number}] (source: {r.chunk.source} > {r.chunk.section})\n{r.chunk.text}"
        for r in retrieved
    )
    return f"Context excerpts:\n\n{excerpts}\n\nQuestion: {question}"


def generate_answer(question: str, retrieved: list[RetrievedChunk], client=None) -> GeneratedAnswer:
    try:
        if client is None:
            if not config.GROQ_API_KEY:
                raise RuntimeError("GROQ_API_KEY is not set. Copy .env.example to .env and add your key.")
            client = Groq(api_key=config.GROQ_API_KEY)

        response = client.chat.completions.create(
            model=config.GROQ_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_user_prompt(question, retrieved)},
            ],
            temperature=0.2,     # low: we want facts from the documents, not creativity
            max_tokens=1500,
        )
        usage = response.usage
        return GeneratedAnswer(
            text=(response.choices[0].message.content or "").strip() or IDK_ANSWER,
            prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
            total_tokens=getattr(usage, "total_tokens", 0) or 0,
        )
    except Exception as e:
        return GeneratedAnswer(text="Sorry, the LLM call failed.", error=f"{type(e).__name__}: {e}")
