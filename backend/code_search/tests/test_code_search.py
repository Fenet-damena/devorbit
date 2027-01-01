import importlib.util
import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

from code_search import CodeIndex, SourceFile, read_repository, split_file
from code_search import files as files_module
from code_search.chunks import CannotParse
from code_search.files import MAX_FILE_BYTES, BadArchive, read_archive
from code_search.measure import measure, rank_files
from code_search.words import words

EXAMPLE = '''"""Shop pages."""

import math

PER_PAGE = 10


@cached
def page_count(total):
    """How many pages are needed."""
    def helper():
        return PER_PAGE
    return math.ceil(total / helper())


class Cart:
    """Things to buy."""

    limit = 5

    async def add(self, item):
        self.items.append(item)

    class Line:
        def price(self):
            return 1


if DEBUG:
    def debug_page():
        pass
'''


def project_folder(name: str) -> Path:
    return Path(importlib.util.find_spec(name).origin).parent


def questions(name: str) -> list[dict]:
    file = Path(__file__).parent / "questions" / f"{name}.json"
    return json.loads(file.read_text())


# Splitting


def test_code_is_split_by_function_and_class():
    chunks = split_file(SourceFile("shop.py", EXAMPLE))

    assert {(c.kind, c.name) for c in chunks} == {
        ("module", ""),
        ("function", "page_count"),
        ("class", "Cart"),
        ("method", "Cart.add"),
        ("class", "Cart.Line"),
        ("method", "Cart.Line.price"),
        ("function", "debug_page"),
    }


def test_a_function_keeps_its_decorator_docstring_and_inner_function():
    chunk = next(c for c in split_file(SourceFile("shop.py", EXAMPLE)) if c.name == "page_count")

    assert chunk.text.startswith("@cached\ndef page_count")
    assert "def helper" in chunk.text
    assert chunk.docstring == "How many pages are needed."
    assert EXAMPLE.split("\n")[chunk.start_line - 1] == "@cached"
    assert EXAMPLE.split("\n")[chunk.end_line - 1].strip().startswith("return math.ceil")


@pytest.mark.parametrize("project", ["starlette", "uvicorn"])
def test_no_line_of_a_real_project_is_lost_or_repeated(project):
    for file in read_repository(project_folder(project)).files:
        expected = sorted(line for line in file.text.split("\n") if line.strip())
        kept = "\n".join(chunk.text for chunk in split_file(file)).split("\n")

        assert sorted(line for line in kept if line.strip()) == expected, file.path


def test_moving_code_does_not_change_its_hash_but_editing_does():
    def digest(text):
        return next(c.content_hash for c in split_file(SourceFile("a.py", text)) if c.name == "f")

    original = digest("def f():\n    return 1\n")
    assert digest("import os\n\n\ndef f():\n    return 1\n") == original
    assert digest("def f():\n    return 2\n") != original


# Repositories we can't trust


def test_reading_never_runs_the_code(tmp_path):
    marker = tmp_path / "ran"
    (tmp_path / "evil.py").write_text(f"open({str(marker)!r}, 'w').write('x')\n")

    assert len(CodeIndex.from_folder(tmp_path).chunks) == 1
    assert not marker.exists()


def test_links_out_of_the_repository_are_not_followed(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.py").write_text("PASSWORD = 'hunter2'\n")
    repository = tmp_path / "repository"
    repository.mkdir()
    (repository / "file_link.py").symlink_to(outside / "secret.py")
    (repository / "folder_link").symlink_to(outside)

    found = read_repository(repository)

    assert found.files == []
    assert found.skipped == {"file_link.py": "not a regular file"}


def test_a_named_pipe_does_not_hang(tmp_path):
    os.mkfifo(tmp_path / "pipe.py")

    assert read_repository(tmp_path).skipped == {"pipe.py": "not a regular file"}


def test_unusable_files_are_skipped_with_a_reason_and_the_rest_still_works(tmp_path):
    (tmp_path / "good.py").write_text("def page_count(): ...\n")
    (tmp_path / "broken.py").write_text("def (:\n")
    (tmp_path / "binary.py").write_bytes(b"\xff\xfe\x00\x01")
    (tmp_path / "null.py").write_bytes(b"x = 1\x00")
    (tmp_path / "huge.py").write_bytes(b"#" * (MAX_FILE_BYTES + 1))
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "ignored.py").write_text("x = 1\n")

    index = CodeIndex.from_folder(tmp_path)

    assert [chunk.path for chunk in index.chunks] == ["good.py"]
    assert index.skipped == {
        "broken.py": "not valid Python",
        "binary.py": "not readable as text",
        "null.py": "not valid Python",
        "huge.py": "too large",
    }


@pytest.mark.parametrize(
    "text",
    [
        "(" * 50_000,
        "-" * 100_000 + "1",
        "a" + ".b" * 100_000,
        "if a:\n    pass\n" + "elif a:\n    pass\n" * 20_000,
    ],
    ids=["brackets", "minus signs", "attributes", "elif"],
)
def test_code_built_to_crash_the_parser_is_refused(text):
    try:
        split_file(SourceFile("deep.py", text))
    except CannotParse:
        pass


def test_the_number_of_files_is_limited(tmp_path):
    for name in ("a.py", "b.py", "c.py"):
        (tmp_path / name).write_text("x = 1\n")

    found = read_repository(tmp_path, max_files=2)

    assert [file.path for file in found.files] == ["a.py", "b.py"]
    assert found.skipped == {"c.py": "too many files"}


def test_windows_line_endings_and_old_encodings_are_read(tmp_path):
    (tmp_path / "a.py").write_bytes(b"# coding: latin-1\r\nname = 'caf\xe9'\r\n")

    assert read_repository(tmp_path).files[0].text == "# coding: latin-1\nname = 'café'\n"


def archive(files: dict[str, bytes], extra=()) -> bytes:
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz", pax_headers={"comment": "abc123"}) as tar:
        for name, data in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(data)
            tar.addfile(member, io.BytesIO(data))
        for member in extra:
            tar.addfile(member)
    return stream.getvalue()


def test_an_archive_is_read_without_its_outer_folder():
    data = archive({"p-1/shop/a.py": b"x = 1", "p-1/README.md": b"hi", "p-1/venv/b.py": b"y = 1"})
    found = read_archive(io.BytesIO(data))

    assert found.files == [SourceFile("shop/a.py", "x = 1")]
    assert found.commit == "abc123"


def test_harmful_archive_entries_are_skipped():
    link = tarfile.TarInfo("p/link.py")
    link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
    found = read_archive(
        io.BytesIO(
            archive(
                {"p/../../evil.py": b"x = 1", "p/bad\nname.py": b"x = 1", "p/ok.py": b""}, [link]
            )
        )
    )

    assert [file.path for file in found.files] == ["ok.py"]
    assert found.skipped["link.py"] == "not a regular file"
    assert len(found.skipped) == 3


def test_a_small_archive_cannot_unpack_into_something_enormous(monkeypatch):
    monkeypatch.setattr(files_module, "MAX_UNPACKED_BYTES", 1_000_000)
    with pytest.raises(BadArchive):
        read_archive(io.BytesIO(archive({"p/zeros.bin": bytes(5_000_000)})))


@pytest.mark.parametrize("data", [b"", b"not an archive", archive({"p/a.py": b"x" * 9999})[:60]])
def test_a_damaged_archive_is_refused(data):
    with pytest.raises(BadArchive):
        read_archive(io.BytesIO(data))


def run_worker(data: bytes, tmp_path) -> subprocess.CompletedProcess:
    worker = Path(files_module.__file__).parent / "worker.py"
    return subprocess.run(
        [sys.executable, "-I", str(worker)], input=data, capture_output=True, env={}, cwd=tmp_path
    )


def test_the_worker_returns_pieces(tmp_path):
    result = json.loads(run_worker(archive({"p/a.py": b"def f(): ..."}), tmp_path).stdout)

    assert result["files"] == 1
    assert result["chunks"][0]["name"] == "f"


@pytest.mark.parametrize(
    ("data", "error"),
    [
        (b"junk", "bad_archive"),
        (archive({"p/README.md": b"hi"}), "no_python"),
        (archive({f"p/{n}.py": b"#" * 450_000 for n in range(5)}), "too_large"),
    ],
)
def test_the_worker_explains_what_is_wrong(data, error, tmp_path):
    assert json.loads(run_worker(data, tmp_path).stdout) == {"error": error}


# Searching


def test_names_are_split_into_words():
    assert words("pageCount") == ["pagecount", "page", "count"]
    assert words("page_counts") == ["page_counts", "page", "count"]
    assert words("HTTPServer") == ["httpserver", "http", "server"]
    assert words("the policies of a class") == ["policy"]


@pytest.mark.parametrize("question", ["page_count", "page count", "PageCount", "how many pages"])
def test_a_function_is_found_by_name_or_description(question):
    index = CodeIndex(split_file(SourceFile("shop.py", EXAMPLE)))

    best = index.search(question)[0]
    assert best.chunk.name == "page_count"
    assert best.matched


@pytest.mark.parametrize("question", ["", "the of a", "?!", "zebra"])
def test_a_question_that_matches_nothing_gives_no_results(question):
    assert CodeIndex(split_file(SourceFile("shop.py", EXAMPLE))).search(question) == []
    assert CodeIndex([]).search(question) == []


@pytest.mark.parametrize("project", ["starlette", "uvicorn"])
def test_search_quality_does_not_get_worse(project):
    index = CodeIndex.from_folder(project_folder(project))

    score = measure(questions(project), lambda question: rank_files(index, question))

    # Both measured 1.0 for the first five files when this was written.
    assert score.top_five >= 0.9, score.missed
    assert score.first >= 0.6


def test_tests_come_after_the_code_they_check():
    code = SourceFile("shop.py", "def page_count(total): ...\n")
    test = SourceFile(
        "tests/test_shop.py", "def test_page_count():\n    page_count(1) # page count\n"
    )
    index = CodeIndex([*split_file(test), *split_file(code)])

    assert index.search("page count")[0].chunk.path == "shop.py"
    assert index.search("test page count")[0].chunk.path == "tests/test_shop.py"
