"""Download a project, split it, and save the pieces, while the user does something else."""

import json
import logging
import subprocess
import sys
import threading
from datetime import timedelta
from pathlib import Path

from django.db import connection, transaction
from django.utils import timezone

from . import github, meaning
from .models import CodeChunk, Repository

logger = logging.getLogger(__name__)

WORKER = Path(__file__).resolve().parent.parent / "code_search" / "worker.py"
WORKER_SECONDS = 60
# If the server restarts halfway, nobody finishes the work. After this, it counts as failed.
GIVE_UP_AFTER = timedelta(minutes=5)
SAVE_TOGETHER = 500

# The free server is small, so each process handles one project at a time.
_one_at_a_time = threading.Semaphore(1)


class IndexingError(Exception):
    def __init__(self, problem: str):
        self.problem = problem
        super().__init__(problem)


def start(repository: Repository) -> None:
    """Continue in the background after the request has been answered."""
    work = threading.Thread(
        target=_run_in_thread, args=(repository.pk, repository.started_at), daemon=True
    )
    transaction.on_commit(work.start)


def _run_in_thread(pk, started_at) -> None:
    try:
        with _one_at_a_time:
            run(pk, started_at)
        # Search by words already works, so this can take its time.
        meaning.add(pk)
    finally:
        connection.close()


def run(pk, started_at) -> None:
    # Matching the start time means an old run can't overwrite a newer one.
    current = Repository.objects.filter(pk=pk, started_at=started_at)
    repository = current.first()
    if repository is None:
        return
    try:
        archive = github.download(repository.github_owner, repository.github_name)
        result = read_project(archive)
        _save(current, result)
    except (github.DownloadError, IndexingError) as error:
        _fail(current, error.problem)
    except Exception:
        logger.exception("Could not index repository %s", pk)
        _fail(current, "unexpected")


def read_project(archive: bytes) -> dict:
    try:
        finished = subprocess.run(
            [sys.executable, "-I", str(WORKER)],
            input=archive,
            capture_output=True,
            timeout=WORKER_SECONDS,
            env={},  # No database address or keys.
        )
        result = json.loads(finished.stdout) if finished.returncode == 0 else {}
    except (subprocess.TimeoutExpired, ValueError):
        result = {}
    if "error" in result:
        raise IndexingError(result["error"])
    if not result:
        raise IndexingError("unreadable")
    return result


def _save(current, result: dict) -> None:
    with transaction.atomic():
        repository = current.select_for_update().first()
        if repository is None:  # Deleted or started again in the meantime.
            return
        repository.chunks.all().delete()
        CodeChunk.objects.bulk_create(
            [CodeChunk(repository=repository, **chunk) for chunk in result["chunks"]],
            batch_size=SAVE_TOGETHER,
        )
        repository.status = Repository.Status.READY
        repository.problem = ""
        repository.commit = result["commit"][:64]
        repository.file_count = result["files"]
        repository.skipped_count = result["skipped"]
        repository.indexed_at = timezone.now()
        repository.meaning_ready_at = None
        repository.meaning_tried_at = None
        repository.save()


def _fail(current, problem: str) -> None:
    current.update(status=Repository.Status.FAILED, problem=problem, updated_at=timezone.now())


def stop_abandoned(repositories) -> None:
    repositories.filter(
        status=Repository.Status.INDEXING, started_at__lt=timezone.now() - GIVE_UP_AFTER
    ).update(status=Repository.Status.FAILED, problem="interrupted")
