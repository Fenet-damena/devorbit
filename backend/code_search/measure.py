"""Step 4: measure how often search finds the right file."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from .chunks import Chunk
from .index import Result


class Search(Protocol):
    chunks: list[Chunk]

    def search(self, question: str, limit: int) -> list[Result]: ...


@dataclass(frozen=True)
class Score:
    first: float  # Share of questions where the right file came first.
    top_five: float  # Share where it was among the first five files.
    average_rank: float  # Mean reciprocal rank: 1.0 if always first, 0.5 if always second.
    missed: tuple[str, ...]  # Questions without a right file in the first five.


SHOWN = 8  # Like the website.


def is_shown(search: "Search", item: dict) -> bool:
    return any(r.chunk.path in item["files"] for r in search.search(item["question"], SHOWN))


def rank_files(index: Search, question: str) -> list[str]:
    results = index.search(question, limit=len(index.chunks))
    return list(dict.fromkeys(result.chunk.path for result in results))


def measure(questions: Sequence[dict], rank: Callable[[str], list[str]]) -> Score:
    ranks = []
    for item in questions:
        files = rank(item["question"])
        ranks.append(min((files.index(f) + 1 for f in item["files"] if f in files), default=0))
    total = len(questions)
    return Score(
        first=sum(rank == 1 for rank in ranks) / total,
        top_five=sum(1 <= rank <= 5 for rank in ranks) / total,
        average_rank=sum(1 / rank for rank in ranks if rank) / total,
        missed=tuple(
            item["question"]
            for item, rank in zip(questions, ranks, strict=True)
            if not 1 <= rank <= 5
        ),
    )
