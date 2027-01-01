"""Search by meaning, combined with search by words."""

import logging
import math
import re
from collections.abc import Sequence

from .chunks import Chunk
from .embeddings import Embedder, EmbeddingError, Vector
from .groups import Group
from .index import CodeIndex, Result
from .words import words

logger = logging.getLogger(__name__)

# So one big group can't fill the whole first page of results.
PIECES_PER_GROUP = 2

# Words that look like code: page_count, PageCount, Cart.total or total().
_CODE_NAME = re.compile(r"\b(?:\w+(?:\.\w+)+|\w*_\w+|[A-Za-z]*[a-z][A-Z]\w*)\b|\b\w+(?=\(\))")


class MeaningIndex:
    """Finds chunks whose meaning is close to the question, even when no word matches."""

    def __init__(
        self,
        by_words: CodeIndex,
        embedder: Embedder,
        groups: Sequence[Group],
        vectors: Sequence[Vector],
    ):
        if len(vectors) != len(groups):
            raise ValueError("Every group needs exactly one vector.")
        self.chunks = by_words.chunks
        self._by_words = by_words
        self._embedder = embedder
        self._groups = groups
        self._vectors = [_unit(vector) for vector in vectors]

    def search(self, question: str, limit: int = 10) -> list[Result]:
        if not question.strip() or not self.chunks:
            return []
        wanted = _unit(self._embedder.embed_question(question))
        scores = [math.sumprod(wanted, vector) for vector in self._vectors]
        best = sorted(range(len(scores)), key=lambda p: (-scores[p], p))

        # Meaning picks the group. Inside it, matching words decide which piece comes first.
        by_words = self._by_words.search(question, len(self.chunks))
        rank = {id(result.chunk): position for position, result in enumerate(by_words)}
        first: list[Result] = []
        rest: list[Result] = []
        for position in best:
            chunks = self._groups[position].chunks
            ordered = sorted(chunks, key=lambda chunk: rank.get(id(chunk), len(rank)))
            results = [Result(chunk, scores[position], ()) for chunk in ordered]
            first += results[:PIECES_PER_GROUP]
            rest += results[PIECES_PER_GROUP:]
        return (first + rest)[:limit]


class HybridIndex:
    """Meaning decides the order, but code that the question names comes first.

    Letting both searches vote was measured too. It was worse, because search by words guesses when
    a question shares no words with the right code.
    """

    def __init__(self, by_words: CodeIndex, by_meaning: MeaningIndex):
        self.chunks = by_words.chunks
        self._by_words = by_words
        self._by_meaning = by_meaning

    def search(self, question: str, limit: int = 10) -> list[Result]:
        by_words = self._by_words.search(question, len(self.chunks))
        if "test" in words(question):  # Tests have no vectors.
            return by_words[:limit]
        try:
            by_meaning = self._by_meaning.search(question, len(self.chunks))
        except EmbeddingError as error:
            logger.warning("Search by meaning failed, using words only: %s", error)
            return by_words[:limit]

        names = {name.lower() for name in _CODE_NAME.findall(question)}
        matched = {id(result.chunk): result.matched for result in by_words}
        ordered = sorted(by_meaning, key=lambda result: not _is_named(result.chunk, names))
        return [
            Result(result.chunk, result.score, matched.get(id(result.chunk), ()))
            for result in ordered[:limit]
        ]


def _is_named(chunk: Chunk, names: set[str]) -> bool:
    name = chunk.name.lower()
    return bool(name) and any(name == wanted or name.endswith(f".{wanted}") for wanted in names)


def _unit(vector: Vector) -> Vector:
    length = math.hypot(*vector)
    return [value / length for value in vector] if length else list(vector)
