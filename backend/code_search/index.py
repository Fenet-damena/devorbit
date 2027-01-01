"""Step 3: search the chunks by words, using BM25.

BM25 gives a chunk more points when it contains a word from the question, most of all when that
word is rare in the project. Long chunks don't win just by containing more words.
"""

import math
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .chunks import CannotParse, Chunk, split_file
from .files import Repository, read_repository
from .words import words

# How quickly repeating a word stops helping, and how much long chunks are held back.
REPEAT_LIMIT = 1.2
LENGTH_EFFECT = 0.75
# Tests repeat the words of the code they check, so they would often come before it. Measured on two
# full projects: without this, the right file came first 7 times in 28. With it, 18 times.
TEST_SCORE = 0.3
# A word in a name says more about the code than the same word in its body.
WEIGHTS = {"name": 4, "path": 2, "docstring": 2, "text": 1}


@dataclass(frozen=True)
class Result:
    chunk: Chunk
    score: float
    matched: tuple[str, ...]  # The words that caused the match, to show people why.


def split_repository(repository: Repository) -> list[Chunk]:
    chunks: list[Chunk] = []
    for file in repository.files:
        try:
            chunks.extend(split_file(file))
        except CannotParse:
            repository.skipped[file.path] = "not valid Python"
    return chunks


class CodeIndex:
    def __init__(self, chunks: Iterable[Chunk], skipped: dict[str, str] | None = None):
        self.chunks = list(chunks)
        self.skipped = skipped or {}
        self._found_in: dict[str, dict[int, int]] = defaultdict(dict)
        self._lengths: list[int] = []
        for position, chunk in enumerate(self.chunks):
            counts = _weighted_words(chunk)
            self._lengths.append(sum(counts.values()))
            for word, count in counts.items():
                self._found_in[word][position] = count
        self._average_length = sum(self._lengths) / len(self._lengths) if self._lengths else 0

    @classmethod
    def from_folder(cls, root: str | Path) -> "CodeIndex":
        repository = read_repository(root)
        return cls(split_repository(repository), repository.skipped)

    def search(self, question: str, limit: int = 10) -> list[Result]:
        scores: dict[int, float] = defaultdict(float)
        matched: dict[int, list[str]] = defaultdict(list)
        asked = dict.fromkeys(words(question))
        for word in asked:
            found_in = self._found_in.get(word)
            if not found_in:
                continue
            total = len(self.chunks)
            rarity = math.log(1 + (total - len(found_in) + 0.5) / (len(found_in) + 0.5))
            for position, count in found_in.items():
                length = self._lengths[position] / self._average_length
                brake = REPEAT_LIMIT * (1 - LENGTH_EFFECT + LENGTH_EFFECT * length)
                scores[position] += rarity * count * (REPEAT_LIMIT + 1) / (count + brake)
                matched[position].append(word)
        if "test" not in asked:
            for position in scores:
                if self.chunks[position].is_test:
                    scores[position] *= TEST_SCORE
        best = sorted(scores, key=lambda position: (-scores[position], position))[:limit]
        return [Result(self.chunks[p], scores[p], tuple(matched[p])) for p in best]


def _weighted_words(chunk: Chunk) -> Counter[str]:
    counts: Counter[str] = Counter()
    for part, weight in WEIGHTS.items():
        for word in words(getattr(chunk, part).removesuffix(".py")):
            counts[word] += weight
    return counts
