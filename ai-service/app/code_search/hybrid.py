"""Search by meaning, with search by words for exact names and as a fallback."""

import logging
import math
import re
from collections.abc import Sequence

from .embeddings import Embedder, EmbeddingError, Vector
from .index import CodeIndex, Result

logger = logging.getLogger(__name__)

# Words that look like code: page_count, PageCount, Cart.total or total().
_CODE_NAME = re.compile(r"\b(?:\w+(?:\.\w+)+|\w*_\w+|[A-Za-z]*[a-z][A-Z]\w*)\b|\b\w+(?=\(\))")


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
    """Meaning decides the order, but code that the question names comes first.

    Giving both searches an equal vote was measured and was much worse: when a question shares no
    words with the right code, search by words guesses, and its guesses pushed the answer down.
    """

    def __init__(self, by_words: CodeIndex, by_meaning: MeaningIndex):
        self.chunks = by_words.chunks
        self._by_words = by_words
        self._by_meaning = by_meaning

    def search(self, question: str, limit: int = 10) -> list[Result]:
        try:
            ordered = self._by_meaning.search(question, len(self.chunks))
        except EmbeddingError as error:
            logger.warning("Search by meaning failed, using words only: %s", error)
            return self._by_words.search(question, limit)
        names = {name.lower() for name in _CODE_NAME.findall(question)}
        named = [result for result in ordered if _is_named(result.chunk.name, names)]
        named_ids = {id(result) for result in named}
        return (named + [result for result in ordered if id(result) not in named_ids])[:limit]


def _is_named(name: str, names: set[str]) -> bool:
    name = name.lower()
    return bool(name) and any(name == wanted or name.endswith(f".{wanted}") for wanted in names)


def _unit(vector: Vector) -> Vector:
    length = math.hypot(*vector)
    return [value / length for value in vector] if length else list(vector)
