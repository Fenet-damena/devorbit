"""Put neighbouring pieces of a file together before asking an AI service about them.

Services count every text they get, and free limits are small. One text per function would use up a
day's limit on a single project.
"""

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import groupby

from .chunks import Chunk

GROUP_CHARACTERS = 6_000


@dataclass(frozen=True)
class Group:
    chunks: tuple[Chunk, ...]  # From one file, in order.

    @property
    def text(self) -> str:
        path = self.chunks[0].path
        names = " ".join(chunk.name for chunk in self.chunks if chunk.name)
        code = "\n\n".join(chunk.text for chunk in self.chunks)
        return f"title: {path} {names[:500]}".strip() + f" | text: {code}"

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(self.text.encode()).hexdigest()


def group_chunks(chunks: Iterable[Chunk], size: int = GROUP_CHARACTERS) -> list[Group]:
    """Leaves out tests, because people look for the code itself."""
    groups: list[Group] = []
    code = (chunk for chunk in chunks if not chunk.is_test)
    for _, in_file in groupby(code, key=lambda chunk: chunk.path):
        current: list[Chunk] = []
        length = 0
        for chunk in in_file:
            if current and length + len(chunk.text) > size:
                groups.append(Group(tuple(current)))
                current, length = [], 0
            current.append(chunk)
            length += len(chunk.text)
        groups.append(Group(tuple(current)))
    return groups
