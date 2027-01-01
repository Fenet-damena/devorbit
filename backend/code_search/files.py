"""Step 1: collect the Python files worth reading. The repository is not trusted."""

import gzip
import io
import os
import tarfile
import tokenize
import zlib
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import BinaryIO

EXCLUDED_FOLDERS = frozenset(
    {".git", ".next", ".tox", ".venv", "__pycache__", "build", "dist", "node_modules", "venv"}
)
MAX_FILE_BYTES = 500_000
MAX_FILES = 5_000
MAX_PATH_LENGTH = 300
MAX_UNPACKED_BYTES = 300_000_000


@dataclass(frozen=True)
class SourceFile:
    path: str  # Relative to the repository, always with forward slashes.
    text: str


@dataclass
class Repository:
    files: list[SourceFile] = field(default_factory=list)
    skipped: dict[str, str] = field(default_factory=dict)  # path -> reason
    commit: str = ""


class BadArchive(Exception):
    pass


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


def read_archive(stream: BinaryIO, max_files: int = MAX_FILES) -> Repository:
    """Read a .tar.gz from GitHub without writing any of it to disk."""
    repository = Repository()
    try:
        with (
            gzip.GzipFile(fileobj=stream) as unpacked,
            tarfile.open(fileobj=_Limited(unpacked), mode="r|") as archive,
        ):
            for member in archive:
                repository.commit = archive.pax_headers.get("comment", "")
                # GitHub puts everything inside one folder named after the project.
                path = PurePosixPath(*PurePosixPath(member.name).parts[1:])
                if path.suffix != ".py" or EXCLUDED_FOLDERS.intersection(path.parts):
                    continue
                name = path.as_posix()
                if len(name) > MAX_PATH_LENGTH or ".." in path.parts or not name.isprintable():
                    repository.skipped[name[:MAX_PATH_LENGTH]] = "unusual name"
                elif not member.isreg():
                    repository.skipped[name] = "not a regular file"
                elif member.size > MAX_FILE_BYTES:
                    repository.skipped[name] = "too large"
                elif len(repository.files) >= max_files:
                    repository.skipped[name] = "too many files"
                else:
                    try:
                        text = _decode(archive.extractfile(member).read())
                        repository.files.append(SourceFile(name, text))
                    except _Skip as skip:
                        repository.skipped[name] = str(skip)
    except (tarfile.TarError, OSError, EOFError, ValueError, zlib.error) as error:
        raise BadArchive(type(error).__name__) from None
    return repository


class _Limited:
    """Stops a small download that unpacks into something enormous."""

    def __init__(self, stream: BinaryIO):
        self._stream = stream
        self._left = MAX_UNPACKED_BYTES

    def read(self, size: int) -> bytes:
        data = self._stream.read(size)
        self._left -= len(data)
        if self._left < 0:
            raise ValueError("The archive unpacks into too much data.")
        return data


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
    return _decode(data)


def _decode(data: bytes) -> str:
    if len(data) > MAX_FILE_BYTES:
        raise _Skip("too large")
    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
        text = data.decode(encoding)
        text.encode()  # Some old encodings can produce text that can't be saved.
    except (SyntaxError, UnicodeError, LookupError):
        raise _Skip("not readable as text") from None
    return text.replace("\r\n", "\n").replace("\r", "\n")
