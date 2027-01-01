"""Download public projects from GitHub. Never contacts any other address."""

import re
import time
import urllib.error
import urllib.request

MAX_DOWNLOAD_BYTES = 20_000_000
MAX_SECONDS = 60

_LINK = re.compile(
    r"(?:(?:https?://)?(?:www\.)?github\.com/)?"
    r"(?P<owner>[A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/(?P<name>[A-Za-z0-9._-]{1,100}?)"
    r"(?:\.git)?(?:[/?#].*)?",
    re.ASCII | re.DOTALL,
)


class DownloadError(Exception):
    def __init__(self, problem: str):
        self.problem = problem
        super().__init__(problem)


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


_opener = urllib.request.build_opener(_NoRedirects)


def parse_link(link: str) -> tuple[str, str] | None:
    """Understands "owner/name" and any page inside a project on github.com."""
    match = _LINK.fullmatch(link.strip())
    if not match or match["name"] in {".", ".."}:
        return None
    return match["owner"], match["name"]


def download(owner: str, name: str) -> bytes:
    # This address needs no account, and doesn't count toward GitHub's small API limit.
    url = f"https://codeload.github.com/{owner}/{name}/tar.gz/HEAD"
    request = urllib.request.Request(url, headers={"User-Agent": "DevOrbit"})
    deadline = time.monotonic() + MAX_SECONDS
    data = bytearray()
    try:
        with _opener.open(request, timeout=15) as response:
            while part := response.read(64 * 1024):
                data += part
                if len(data) > MAX_DOWNLOAD_BYTES:
                    raise DownloadError("too_large")
                if time.monotonic() > deadline:
                    raise DownloadError("github_unavailable")
    except urllib.error.HTTPError as error:
        problem = "not_found" if error.code in {301, 302, 404} else "github_unavailable"
        raise DownloadError(problem) from None
    except OSError:
        raise DownloadError("github_unavailable") from None
    return bytes(data)
