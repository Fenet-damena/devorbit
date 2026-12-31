"""Search by meaning, and combine it with search by words."""

import math
from collections import defaultdict
from collections.abc import Sequence

from .embeddings import Embedder, Vector
from .index import CodeIndex, Result

# The usual value for this method. Higher means the exact position matters less.
RANK_SMOOTHING = 60


class MeaningIndex:
    """Finds chunks whose meaning is close to the question, even when no word matches."""

    def __init__(self, index: CodeIndex, embedder: Embedder, vectors: Sequence[Vector]):
        if len(vectors) != len(index.chunks):
            raise ValueError("Every chunk needs exactly one vector.")
        self.chunks = index.chunks
        self._embedder = embedder
        self._vectors = [_unit(vector) for vector in vectors]

    def search(self, question: str, limit: int = 10) -> list[Result]:
        if not question.strip() or not self.chunks:
            return []
        wanted = _unit(self._embedder.embed_question(question))
        scores = [math.sumprod(wanted, vector) for vector in self._vectors]
        best = sorted(range(len(scores)), key=lambda p: (-scores[p], p))[:limit]
        return [Result(self.chunks[p], scores[p], ()) for p in best]


class HybridIndex:
    """Uses both searches. A chunk that is high in both lists wins.

    The two kinds of score can't be compared, so only the positions in each list are used. This is
    called reciprocal rank fusion.
    """

    def __init__(self, by_words: CodeIndex, by_meaning: MeaningIndex):
        self.chunks = by_words.chunks
        self._searches = (by_words, by_meaning)

    def search(self, question: str, limit: int = 10) -> list[Result]:
        scores: dict[int, float] = defaultdict(float)
        found: dict[int, Result] = {}
        for search in self._searches:
            for rank, result in enumerate(search.search(question, len(self.chunks)), 1):
                key = id(result.chunk)
                scores[key] += 1 / (RANK_SMOOTHING + rank)
                found.setdefault(key, result)
        best = sorted(scores, key=lambda key: -scores[key])[:limit]
        return [Result(found[key].chunk, scores[key], found[key].matched) for key in best]


def _unit(vector: Vector) -> Vector:
    length = math.hypot(*vector)
    return [value / length for value in vector] if length else list(vector)
