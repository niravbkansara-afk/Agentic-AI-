"""
STAGE 2 — Chunking.

A whole document is too big to send to the LLM for every question, and
one big embedding would mix many topics together. So we cut each
document into small, focused pieces called chunks.

How we cut:
  1. Split the document at its headings (## Tokens, ## Temperature, ...),
     so a chunk never mixes two topics.
  2. Inside a section, pack whole paragraphs together until the chunk
     reaches CHUNK_SIZE characters.
  3. Overlap: if the last paragraph of a chunk is short, repeat it at the
     start of the next chunk, so an idea that sits on the border isn't lost.
"""

import re
from dataclasses import dataclass

OVERLAP_MAX_CHARS = 200   # only short paragraphs are repeated as overlap


@dataclass
class Chunk:
    id: str        # e.g. "day1_llm_basics.md#3"
    source: str    # file name
    section: str   # heading the chunk came from
    text: str      # the chunk text itself


def _split_sections(text: str) -> list[tuple[str, str]]:
    """Return (heading, body) pairs. Text before the first heading gets the title."""
    sections, heading, body = [], "Introduction", []
    for line in text.splitlines():
        match = re.match(r"^#{1,6}\s+(.*)", line)
        if match:
            if "".join(body).strip():
                sections.append((heading, "\n".join(body)))
            heading, body = match.group(1).strip(), []
        else:
            body.append(line)
    if "".join(body).strip():
        sections.append((heading, "\n".join(body)))
    return sections


def _split_long_paragraph(paragraph: str, max_chars: int) -> list[str]:
    """A paragraph longer than max_chars is cut at sentence ends."""
    sentences = re.split(r"(?<=[.!?])\s+", paragraph)
    pieces, current = [], ""
    for sentence in sentences:
        if current and len(current) + 1 + len(sentence) > max_chars:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        pieces.append(current)
    return pieces


def chunk_document(source: str, text: str, max_chars: int) -> list[Chunk]:
    chunks: list[Chunk] = []

    for heading, body in _split_sections(text):
        paragraphs = []
        for p in re.split(r"\n\s*\n", body):
            p = p.strip()
            if not p:
                continue
            paragraphs.extend([p] if len(p) <= max_chars else _split_long_paragraph(p, max_chars))

        current: list[str] = []
        for paragraph in paragraphs:
            if current and len("\n\n".join(current + [paragraph])) > max_chars:
                chunks.append(Chunk(f"{source}#{len(chunks)}", source, heading, "\n\n".join(current)))
                last = current[-1]
                # overlap: carry a short last paragraph into the next chunk
                fits = len(last) + 2 + len(paragraph) <= max_chars
                current = [last] if len(last) <= OVERLAP_MAX_CHARS and fits else []
            current.append(paragraph)

        if current:
            chunks.append(Chunk(f"{source}#{len(chunks)}", source, heading, "\n\n".join(current)))

    return chunks
