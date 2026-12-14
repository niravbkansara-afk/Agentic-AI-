"""
DAY 5 UPGRADE — BM25 keyword search.

Vector search matches MEANING. BM25 matches exact WORDS.
A chunk gets a high BM25 score when:
  1. the question's words appear in it often (but each extra repeat counts a bit less),
  2. those words are RARE across all chunks ("the" counts ~0, "429" counts a lot),
  3. it is not long just for the sake of it (long chunks get no free bonus).

Written by hand (no extra library) so every step is visible.
"""

import math
import re
from collections import Counter

from app.rag.chunker import Chunk

K1 = 1.5   # how fast repeats stop adding score (term-frequency saturation)
B = 0.75   # how strongly long chunks are penalised (length normalisation)

STOPWORDS = set("""
a an the and or but if then so to of in on at by for with from as is are was were be been being it its this
that these those i me my we our you your he she they them their what which who whom how why when where do does
did done can could should would will shall may might must not no yes than too very just about into over under
again more most some any each all both few other such only own same also there here up down out off get got
""".split())

TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    """Lowercase words; keeps codes like 'err-4031', 'max_tokens', 'gpt-oss-20b' as one word."""
    words = []
    for w in TOKEN_RE.findall(text.lower()):
        if w in STOPWORDS:
            continue
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]          # tiny plural fix: "tokens" -> "token"
        words.append(w)
    return words


class BM25Index:
    def __init__(self, chunks: list[Chunk]):
        # the section heading is searchable too, it often names the topic
        self.docs = [tokenize(f"{c.section} {c.text}") for c in chunks]
        self.tf = [Counter(d) for d in self.docs]
        self.lengths = [len(d) for d in self.docs]
        self.avg_len = sum(self.lengths) / max(1, len(self.lengths))
        n = len(self.docs)
        df = Counter(w for d in self.docs for w in set(d))
        # inverse document frequency: rare words get a big weight
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}

    def scores(self, query: str) -> list[float]:
        q = tokenize(query)
        out = []
        for tf, length in zip(self.tf, self.lengths):
            s = 0.0
            for w in q:
                f = tf.get(w, 0)
                if f:
                    norm = K1 * (1 - B + B * length / self.avg_len)
                    s += self.idf[w] * f * (K1 + 1) / (f + norm)
            out.append(s)
        return out

    def search(self, query: str, top_k: int) -> list[tuple[int, float]]:
        """Return (chunk position, score) for the best matches with score > 0."""
        scored = [(i, s) for i, s in enumerate(self.scores(query)) if s > 0]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]
