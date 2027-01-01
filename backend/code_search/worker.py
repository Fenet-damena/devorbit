"""Reads a downloaded project in a process of its own, with limits and without any secrets.

If harmful code manages to crash Python's parser, only this process stops, not the website's API.
Usage: python -I -m code_search.worker < project.tar.gz > pieces.json
"""

import json
import resource
import sys
from dataclasses import asdict
from pathlib import Path

MEMORY_BYTES = 350_000_000
CPU_SECONDS = 40
MAX_TEXT = 2_000_000  # Characters of code per project.


def main() -> int:
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))  # Can't write files.

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from code_search.files import BadArchive, read_archive
    from code_search.index import split_repository

    try:
        repository = read_archive(sys.stdin.buffer)
    except BadArchive:
        return _answer({"error": "bad_archive"})
    if sum(len(file.text) for file in repository.files) > MAX_TEXT:
        return _answer({"error": "too_large"})
    chunks = split_repository(repository)
    if not chunks:
        return _answer({"error": "no_python"})
    return _answer(
        {
            "commit": repository.commit,
            "files": len({chunk.path for chunk in chunks}),
            "skipped": len(repository.skipped),
            "chunks": [asdict(chunk) for chunk in chunks],
        }
    )


def _answer(data: dict) -> int:
    sys.stdout.write(json.dumps(data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
