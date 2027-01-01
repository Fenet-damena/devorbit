import io
import urllib.error

import pytest

from repositories import github


@pytest.mark.parametrize(
    "link",
    [
        "encode/starlette",
        "https://github.com/encode/starlette",
        "http://www.github.com/encode/starlette/",
        " github.com/encode/starlette.git ",
        "https://github.com/encode/starlette/blob/main/README.md?x=1#top",
    ],
)
def test_links_to_a_project_are_understood(link):
    assert github.parse_link(link) == ("encode", "starlette")


@pytest.mark.parametrize(
    "link",
    [
        "",
        "starlette",
        "https://gitlab.com/encode/starlette",
        "https://github.com.evil.com/encode/starlette",
        "https://evil.com/github.com/encode/starlette",
        "https://github.com@evil.com/a/b",
        "http://127.0.0.1/a/b",
        "file:///etc/passwd",
        "../../etc",
        "a/..",
        "encode/star lette",
        "encode/star\nlette",
        "https://github.com/encode",
    ],
)
def test_other_addresses_are_refused(link):
    assert github.parse_link(link) is None


class Answer(io.BytesIO):
    def __enter__(self):
        return self


def answer_with(monkeypatch, result):
    def open_(request, timeout):
        assert request.full_url == "https://codeload.github.com/a/b/tar.gz/HEAD"
        if isinstance(result, Exception):
            raise result
        return Answer(result)

    monkeypatch.setattr(github._opener, "open", open_)


def test_a_project_is_downloaded(monkeypatch):
    answer_with(monkeypatch, b"data")
    assert github.download("a", "b") == b"data"


@pytest.mark.parametrize(
    ("result", "problem"),
    [
        (urllib.error.HTTPError("", 404, "", {}, None), "not_found"),
        (urllib.error.HTTPError("", 302, "", {}, None), "not_found"),
        (urllib.error.HTTPError("", 500, "", {}, None), "github_unavailable"),
        (TimeoutError(), "github_unavailable"),
        (b"x" * 11, "too_large"),
    ],
)
def test_download_problems(monkeypatch, result, problem):
    monkeypatch.setattr(github, "MAX_DOWNLOAD_BYTES", 10)
    answer_with(monkeypatch, result)
    with pytest.raises(github.DownloadError) as error:
        github.download("a", "b")
    assert error.value.problem == problem
