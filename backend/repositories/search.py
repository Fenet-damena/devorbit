"""Search one saved project. Recently used projects stay in memory, so later questions are fast."""

from functools import lru_cache

from code_search import CodeIndex, HybridIndex, MeaningIndex, Result
from code_search.embeddings import EmbeddingError
from code_search.groups import group_chunks

from . import meaning
from .models import Repository


def search(repository: Repository, question: str, limit: int) -> tuple[list[Result], bool]:
    """The results, and whether meaning was used. Falls back to words when the AI can't help."""
    by_words = _word_index(repository.pk, repository.indexed_at)
    if meaning.is_enabled() and repository.meaning_ready_at:
        both = _hybrid_index(repository.pk, repository.indexed_at, repository.meaning_ready_at)
        if both:
            try:
                # Remembered, so the search below doesn't ask the AI service again.
                meaning.QuestionEmbedder().embed_question(question)
                return both.search(question, limit), True
            except EmbeddingError:
                pass
    return by_words.search(question, limit), False


# The dates are part of the key, so new code or new vectors are never mixed with old ones.


@lru_cache(maxsize=2)
def _word_index(pk, indexed_at) -> CodeIndex:
    return CodeIndex(meaning.saved_chunks(pk))


@lru_cache(maxsize=2)
def _hybrid_index(pk, indexed_at, meaning_ready_at) -> HybridIndex | None:
    by_words = _word_index(pk, indexed_at)
    groups = group_chunks(by_words.chunks)
    vectors = meaning.load_vectors(groups)
    if vectors is None:
        return None
    return HybridIndex(
        by_words, MeaningIndex(by_words, meaning.QuestionEmbedder(), groups, vectors)
    )
