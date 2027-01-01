"""Step 2: split a file into functions, methods, classes and what is left over.

Python's own parser finds the edges, so a function is never cut in half.
"""

import ast
import hashlib
import re
import warnings
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from .files import SourceFile

Function = ast.FunctionDef | ast.AsyncFunctionDef

_TEST_PATH = re.compile(r"(^|/)(tests?|testing)/|(^|/)(test_[^/]*|[^/]*_test|conftest)\.py$")


@dataclass(frozen=True)
class Chunk:
    path: str
    kind: Literal["module", "class", "function", "method"]
    name: str  # For example "Cart.total". Empty for a module.
    start_line: int
    end_line: int
    text: str
    docstring: str = ""

    @property
    def is_test(self) -> bool:
        return bool(_TEST_PATH.search(self.path))

    @property
    def content_hash(self) -> str:
        """Changes only when the code changes, so unchanged code needn't be indexed again."""
        return hashlib.sha256(f"{self.name}\0{self.text}".encode()).hexdigest()


class CannotParse(Exception):
    pass


def split_file(file: SourceFile) -> list[Chunk]:
    """Every line of code ends up in exactly one chunk."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(file.text)
        return _Splitter(file).split(tree)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        raise CannotParse(f"{file.path}: {type(error).__name__}") from None


class _Splitter:
    def __init__(self, file: SourceFile):
        self.path = file.path
        self.lines = file.text.split("\n")
        self.chunks: list[Chunk] = []

    def split(self, tree: ast.Module) -> list[Chunk]:
        self._container(tree, "module", "", 1, len(self.lines))
        return sorted(self.chunks, key=lambda chunk: (chunk.start_line, -chunk.end_line))

    def _container(
        self,
        node: ast.Module | ast.ClassDef,
        kind: Literal["module", "class"],
        name: str,
        start,
        end,
    ) -> None:
        """Give each function its own chunk, and keep the remaining lines together."""
        taken: set[int] = set()
        for child in _definitions(node):
            first, last = _line_range(child)
            taken.update(range(first, last + 1))
            child_name = f"{name}.{child.name}" if name else child.name
            if isinstance(child, ast.ClassDef):
                self._container(child, "class", child_name, first, last)
            else:
                function_kind = "method" if kind == "class" else "function"
                self._add(child, function_kind, child_name, range(first, last + 1))
        self._add(node, kind, name, [n for n in range(start, end + 1) if n not in taken])

    def _add(self, node, kind, name: str, numbers) -> None:
        numbers = list(numbers)
        while numbers and not self.lines[numbers[0] - 1].strip():
            numbers.pop(0)
        while numbers and not self.lines[numbers[-1] - 1].strip():
            numbers.pop()
        if not numbers:
            return
        text = "\n".join(self.lines[number - 1] for number in numbers)
        docstring = ast.get_docstring(node) or ""
        self.chunks.append(Chunk(self.path, kind, name, numbers[0], numbers[-1], text, docstring))


def _definitions(node: ast.AST) -> Iterator[Function | ast.ClassDef]:
    """Functions and classes directly inside a node, also under "if" or "try"."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, Function | ast.ClassDef):
            yield child
        elif isinstance(child, ast.stmt | ast.ExceptHandler | ast.match_case):
            yield from _definitions(child)


def _line_range(node: Function | ast.ClassDef) -> tuple[int, int]:
    first = min([node.lineno, *(decorator.lineno for decorator in node.decorator_list)])
    return first, node.end_lineno
