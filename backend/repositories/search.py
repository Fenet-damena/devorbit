"""Search one saved project. Recently used projects stay in memory, so later questions are fast."""

from functools import lru_cache

from code_search import Chunk, CodeIndex, Result

from .models import CodeChunk, Repository

FIELDS = ("path", "kind", "name", "start_line", "end_line", "text", "docstring")


def search(repository: Repository, question: str, limit: int) -> list[Result]:
    return _index(repository.pk, repository.indexed_at).search(question, limit)


@lru_cache(maxsize=2)
def _index(pk, indexed_at) -> CodeIndex:  # A new indexed_at means the code is new too.
    rows = CodeChunk.objects.filter(repository_id=pk).order_by("pk").values(*FIELDS)
    return CodeIndex(Chunk(**row) for row in rows)
