"""Step 1: collect the Python files worth reading. The repository is not trusted."""

import io
import os
import tokenize
from dataclasses import dataclass, field
from pathlib import Path

EXCLUDED_FOLDERS = frozenset(
    {".git", ".next", ".tox", ".venv", "__pycache__", "build", "dist", "node_modules", "venv"}
)
MAX_FILE_BYTES = 500_000
MAX_FILES = 5_000


@dataclass(frozen=True)
class SourceFile:
    path: str  # Relative to the repository, always with forward slashes.
    text: str


@dataclass
class Repository:
    files: list[SourceFile] = field(default_factory=list)
    skipped: dict[str, str] = field(default_factory=dict)  # path -> reason


def read_repository(
    root: str | Path,
    excluded_folders: frozenset[str] = EXCLUDED_FOLDERS,
    max_files: int = MAX_FILES,
) -> Repository:
    root = Path(root).resolve(strict=True)
    repository = Repository()
    for folder, subfolders, names in os.walk(root, followlinks=False):
        subfolders[:] = sorted(name for name in subfolders if name not in excluded_folders)
        for name in sorted(names):
            if not name.endswith(".py"):
                continue
            file = Path(folder, name)
            path = file.relative_to(root).as_posix()
            if len(repository.files) >= max_files:
                repository.skipped[path] = "too many files"
                continue
            try:
                repository.files.append(SourceFile(path, _read(file)))
            except _Skip as skip:
                repository.skipped[path] = str(skip)
    return repository


class _Skip(Exception):
    pass


def _read(file: Path) -> str:
    # A link could point outside the repository, for example at a password file.
    if file.is_symlink() or not file.is_file():
        raise _Skip("not a regular file")
    try:
        with file.open("rb") as stream:
            data = stream.read(MAX_FILE_BYTES + 1)
    except OSError:
        raise _Skip("could not be read") from None
    if len(data) > MAX_FILE_BYTES:
        raise _Skip("too large")
    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
        text = data.decode(encoding)
    except (SyntaxError, UnicodeDecodeError, LookupError):
        raise _Skip("not readable as text") from None
    return text.replace("\r\n", "\n").replace("\r", "\n")
