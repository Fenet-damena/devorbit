"""Search by meaning for saved projects, inside the small daily limit of a free AI service.

Only public code is saved here, so only public code is ever sent.
"""

import hashlib
import logging
import threading
from array import array
from datetime import UTC, datetime, timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.utils import timezone

from code_search import Chunk, GeminiEmbedder
from code_search.embeddings import EmbeddingError, QuotaReached, Vector
from code_search.groups import Group, group_chunks

from .models import CodeVector, Repository

logger = logging.getLogger(__name__)

# Google's free plan stopped after about 1,000 texts in a day. Questions have a share of their own,
# so adding projects can't stop people from searching.
CODE_PER_DAY = 600
QUESTIONS_PER_DAY = 300
GROUPS_PER_PROJECT = 200
SAVE_TOGETHER = 5
TRY_AGAIN_AFTER = timedelta(hours=1)
DAY = 24 * 60 * 60

_one_at_a_time = threading.Semaphore(1)


def is_enabled() -> bool:
    return bool(settings.GEMINI_API_KEY)


def add(pk) -> None:
    """Get a vector for every group of a project. Safe to stop and repeat at any moment."""
    if not is_enabled():
        return
    with _one_at_a_time:
        repository = Repository.objects.filter(pk=pk, status=Repository.Status.READY).first()
        if repository is None or repository.meaning_ready_at:
            return
        this_code = Repository.objects.filter(pk=pk, indexed_at=repository.indexed_at)
        this_code.update(meaning_tried_at=timezone.now())
        try:
            _get_missing_vectors(group_chunks(saved_chunks(pk)))
        except EmbeddingError as error:
            logger.warning("No search by meaning for repository %s yet: %s", pk, error)
            return
        this_code.update(meaning_ready_at=timezone.now())


def start_again_if_needed(repository: Repository) -> None:
    """The daily limit or a restart can stop the work, so continue when someone uses the project."""
    if not is_enabled() or repository.meaning_ready_at:
        return
    tried = repository.meaning_tried_at
    if tried and tried > timezone.now() - TRY_AGAIN_AFTER:
        return
    # Claimed here, so several questions at once start the work only one time.
    claimed = Repository.objects.filter(pk=repository.pk, meaning_tried_at=tried).update(
        meaning_tried_at=timezone.now()
    )
    if claimed:
        threading.Thread(target=_add_in_thread, args=(repository.pk,), daemon=True).start()


def _add_in_thread(pk) -> None:
    try:
        add(pk)
    finally:
        connection.close()


def saved_chunks(pk) -> list[Chunk]:
    fields = ("path", "kind", "name", "start_line", "end_line", "text", "docstring")
    rows = Repository.objects.get(pk=pk).chunks.order_by("pk").values(*fields)
    return [Chunk(**row) for row in rows]


def load_vectors(groups: list[Group]) -> list[Vector] | None:
    """None if even one is missing, because a partly finished search would hide code."""
    hashes = [group.content_hash for group in groups]
    rows = CodeVector.objects.filter(content_hash__in=hashes, model=_embedder().name)
    found = dict(rows.values_list("content_hash", "data"))
    if not all(digest in found for digest in hashes):
        return None
    return [array("f", bytes(found[digest])).tolist() for digest in hashes]


def _get_missing_vectors(groups: list[Group]) -> None:
    if len(groups) > GROUPS_PER_PROJECT:
        raise EmbeddingError("The project is too big for the free plan.")
    embedder = _embedder()
    texts = {group.content_hash: group.text for group in groups}
    have = CodeVector.objects.filter(content_hash__in=texts, model=embedder.name)
    for digest in have.values_list("content_hash", flat=True):
        del texts[digest]
    missing = list(texts.items())
    for start in range(0, len(missing), SAVE_TOGETHER):
        part = missing[start : start + SAVE_TOGETHER]
        _spend("code", len(part), CODE_PER_DAY)
        vectors = embedder.embed_code([text for _, text in part])
        CodeVector.objects.bulk_create(
            [
                CodeVector(
                    content_hash=digest, model=embedder.name, data=array("f", vector).tobytes()
                )
                for (digest, _), vector in zip(part, vectors, strict=True)
            ],
            ignore_conflicts=True,
        )


class QuestionEmbedder:
    """Remembers questions for a day, and gives up quickly because a person is waiting."""

    def __init__(self):
        self._embedder = _embedder(attempts=1, timeout=8)
        self.name = self._embedder.name

    def embed_code(self, texts):
        return self._embedder.embed_code(texts)

    def embed_question(self, question: str) -> Vector:
        digest = hashlib.sha256(f"{self.name}\0{question}".encode()).hexdigest()
        vector = cache.get(f"question:{digest}")
        if vector is None:
            _spend("question", 1, QUESTIONS_PER_DAY)
            vector = self._embedder.embed_question(question)
            cache.set(f"question:{digest}", vector, DAY)
        return vector


def _embedder(**options) -> GeminiEmbedder:
    return GeminiEmbedder(settings.GEMINI_API_KEY, **options)


def _spend(kind: str, amount: int, limit: int) -> None:
    # Google starts a new day at midnight in California.
    day = (datetime.now(UTC) - timedelta(hours=8)).date()
    key = f"ai:{kind}:{day}"
    cache.add(key, 0, 2 * DAY)
    if cache.incr(key, amount) > limit:
        raise QuotaReached("Our own daily limit is used up.")
