import io
import tarfile
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone

from repositories import github, indexing, views
from repositories.models import CodeChunk, Repository

URL = "/api/v1/repositories"
pytestmark = pytest.mark.django_db


def project(text="def page_count(total):\n    return total // 10\n") -> bytes:
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz", pax_headers={"comment": "c0ffee"}) as tar:
        member = tarfile.TarInfo("shop-1/shop/pages.py")
        member.size = len(text)
        tar.addfile(member, io.BytesIO(text.encode()))
    return stream.getvalue()


@pytest.fixture(autouse=True)
def no_background(monkeypatch):
    """Do the work at once, with a pretend GitHub."""
    monkeypatch.setattr(indexing, "start", lambda r: indexing.run(r.pk, r.started_at))
    monkeypatch.setattr(github, "download", lambda owner, name: project())


def user_client(email="one@example.com") -> Client:
    client = Client()
    client.force_login(get_user_model().objects.create_user(email, "orbit-lantern-42"))
    return client


@pytest.fixture
def user():
    return user_client()


def add(client, link="https://github.com/shop/shop"):
    return client.post(URL, {"link": link}, content_type="application/json")


def ask(client, pk, question="how many pages"):
    return client.post(
        f"{URL}/{pk}/search", {"question": question}, content_type="application/json"
    )


def test_add_a_project_and_find_code_in_it(user):
    response = add(user)
    assert response.status_code == 201
    pk = response.json()["data"]["repository"]["id"]

    saved = user.get(f"{URL}/{pk}").json()["data"]["repository"]
    assert saved["status"] == "ready"
    assert saved["full_name"] == "shop/shop"
    assert saved["file_count"] == 1

    result = ask(user, pk).json()["data"]["results"][0]
    assert result["name"] == "page_count"
    assert result["link"] == "https://github.com/shop/shop/blob/c0ffee/shop/pages.py#L1-L2"
    assert result["matched"] == ["page"]


def test_nobody_can_reach_someone_elses_project(user):
    pk = add(user).json()["data"]["repository"]["id"]
    stranger = user_client("two@example.com")

    assert stranger.get(URL).json()["data"]["repositories"] == []
    assert stranger.get(f"{URL}/{pk}").status_code == 404
    assert ask(stranger, pk).status_code == 404
    assert stranger.post(f"{URL}/{pk}/index").status_code == 404
    assert stranger.delete(f"{URL}/{pk}").status_code == 404
    assert Repository.objects.count() == 1


def test_signed_out_visitors_are_refused(client):
    assert client.get(URL).status_code == 401
    assert add(client).status_code == 401
    assert ask(client, 1).status_code == 401


def test_forged_requests_are_refused():
    get_user_model().objects.create_user("one@example.com", "orbit-lantern-42")
    client = Client(enforce_csrf_checks=True)
    client.login(username="one@example.com", password="orbit-lantern-42")

    assert add(client).status_code == 403


def test_the_same_project_is_added_once(user):
    add(user)
    response = add(user, "SHOP/Shop")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "already_added"


def test_limits_per_user_and_in_total(user, monkeypatch):
    for name in ("a", "b", "c"):
        assert add(user, f"shop/{name}").status_code == 201
    assert add(user, "shop/d").json()["error"]["code"] == "project_limit"

    monkeypatch.setattr(views, "PROJECTS_IN_TOTAL", 3)
    other = user_client("two@example.com")
    assert add(other, "shop/a").json()["error"]["code"] == "demo_full"


def test_downloads_and_questions_are_limited(user, monkeypatch):
    monkeypatch.setattr(views, "DOWNLOADS_PER_USER", 1)
    monkeypatch.setattr(views, "QUESTIONS_PER_MINUTE", 1)
    pk = add(user).json()["data"]["repository"]["id"]

    assert add(user, "shop/b").status_code == 429
    assert [ask(user, pk).status_code for _ in range(2)] == [200, 429]


@pytest.mark.parametrize("problem", ["not_found", "too_large", "github_unavailable"])
def test_download_problems_are_explained_and_can_be_tried_again(user, problem):
    with patch.object(github, "download", side_effect=github.DownloadError(problem)):
        pk = add(user).json()["data"]["repository"]["id"]
    failed = user.get(f"{URL}/{pk}").json()["data"]["repository"]
    assert failed["status"] == "failed"
    assert len(failed["problem"]) > 20
    assert ask(user, pk).status_code == 409

    user.post(f"{URL}/{pk}/index")
    assert user.get(f"{URL}/{pk}").json()["data"]["repository"]["status"] == "ready"


def test_reading_again_replaces_the_old_code(user, monkeypatch):
    pk = add(user).json()["data"]["repository"]["id"]
    assert ask(user, pk, "total").json()["data"]["results"]

    monkeypatch.setattr(github, "download", lambda *_: project("def send_mail(): ...\n"))
    user.post(f"{URL}/{pk}/index")

    assert ask(user, pk, "total").json()["data"]["results"] == []
    assert ask(user, pk, "mail").json()["data"]["results"][0]["name"] == "send_mail"
    assert CodeChunk.objects.count() == 1


def test_an_unexpected_mistake_does_not_leave_the_project_waiting(user):
    with patch.object(indexing, "read_project", side_effect=RuntimeError("secret detail")):
        pk = add(user).json()["data"]["repository"]["id"]

    response = user.get(f"{URL}/{pk}")
    assert response.json()["data"]["repository"]["status"] == "failed"
    assert "secret" not in response.content.decode()


def test_work_lost_in_a_restart_is_noticed(user, monkeypatch):
    monkeypatch.setattr(indexing, "start", lambda repository: None)
    pk = add(user).json()["data"]["repository"]["id"]
    assert user.get(f"{URL}/{pk}").json()["data"]["repository"]["status"] == "indexing"

    Repository.objects.update(started_at=timezone.now() - timedelta(minutes=6))
    saved = user.get(f"{URL}/{pk}").json()["data"]["repository"]
    assert saved["status"] == "failed"
    assert "restarted" in saved["problem"]


def test_an_old_run_cannot_overwrite_a_newer_one(user):
    pk = add(user).json()["data"]["repository"]["id"]
    before = Repository.objects.get()

    indexing.run(pk, before.started_at - timedelta(seconds=1))
    assert Repository.objects.get().indexed_at == before.indexed_at


def test_deleting_removes_the_code(user):
    pk = add(user).json()["data"]["repository"]["id"]

    assert user.delete(f"{URL}/{pk}").status_code == 200
    assert not CodeChunk.objects.exists()


@pytest.mark.parametrize("question", ["", "   ", "x" * 501])
def test_unusable_questions_are_refused(user, question):
    pk = add(user).json()["data"]["repository"]["id"]
    assert ask(user, pk, question).status_code == 400


def test_the_reader_gets_no_secrets(monkeypatch):
    with patch("repositories.indexing.subprocess.run") as run:
        run.return_value.returncode = 1
        with pytest.raises(indexing.IndexingError):
            indexing.read_project(b"")
    assert run.call_args.kwargs["env"] == {}
