import json
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone

from code_search import GeminiEmbedder
from code_search.embeddings import EmbeddingError
from repositories import meaning
from repositories.models import CodeChunk, CodeVector, Repository

pytestmark = pytest.mark.django_db
CODE = {
    "shop/session.py": "def keep_session(cookie): ...",
    "shop/mail.py": "def send_mail(address): ...",
    "tests/test_shop.py": "def test_session(): ...",
}


class Google:
    """Pretends that "session" and "sign in" mean the same."""

    def __init__(self):
        self.code, self.questions, self.problem = [], [], None

    def vector(self, text):
        close = "session" in text or "sign in" in text
        return [1.0, 0.0, 0.0] if close else [0.0, 1.0, 0.0]


@pytest.fixture(autouse=True)
def google(monkeypatch, settings):
    settings.GEMINI_API_KEY = "test-key-not-real"
    google = Google()

    def embed_code(self, texts):
        if google.problem:
            raise google.problem
        google.code += texts
        return [google.vector(text) for text in texts]

    def embed_question(self, question):
        if google.problem:
            raise google.problem
        google.questions.append(question)
        return google.vector(question)

    monkeypatch.setattr(GeminiEmbedder, "embed_code", embed_code)
    monkeypatch.setattr(GeminiEmbedder, "embed_question", embed_question)
    return google


def add_project(name="shop", email="one@example.com"):
    user, _ = get_user_model().objects.get_or_create(email=email)
    now = timezone.now()
    repository = Repository.objects.create(
        owner=user,
        github_owner="shop",
        github_name=name,
        status="ready",
        started_at=now,
        indexed_at=now,
    )
    for path, text in CODE.items():
        CodeChunk.objects.create(
            repository=repository,
            path=path,
            kind="function",
            name=text.split("(")[0][4:],
            start_line=1,
            end_line=1,
            text=text,
        )
    return repository


def ask(client, repository, question="I have to sign in again"):
    client.force_login(repository.owner)
    response = client.post(
        f"/api/v1/repositories/{repository.pk}/search",
        json.dumps({"question": question}),
        content_type="application/json",
    )
    data = response.json()["data"]
    return [result["name"] for result in data["results"]], data["by_meaning"]


def test_code_is_found_by_meaning(client, google):
    repository = add_project()
    meaning.add(repository.pk)

    names, by_meaning = ask(client, repository)
    assert by_meaning
    assert names[0] == "keep_session"


def test_tests_are_not_sent_and_the_same_code_is_sent_once(google):
    meaning.add(add_project().pk)
    meaning.add(add_project("copy", "two@example.com").pk)

    assert len(google.code) == 2
    assert not any("test_session" in text for text in google.code)
    assert CodeVector.objects.count() == 2
    assert Repository.objects.filter(meaning_ready_at=None).count() == 0


def test_a_repeated_question_is_sent_once(client, google):
    repository = add_project()
    meaning.add(repository.pk)
    ask(client, repository)
    ask(client, repository)

    assert len(google.questions) == 1


def test_words_are_used_when_google_does_not_answer(client, google):
    repository = add_project()
    meaning.add(repository.pk)
    google.problem = EmbeddingError("no answer")

    assert ask(client, repository, "send mail") == (["send_mail"], False)


def test_words_are_used_while_the_work_is_not_finished(client, google):
    repository = add_project()
    google.problem = EmbeddingError("no answer")
    meaning.add(repository.pk)

    repository.refresh_from_db()
    assert repository.meaning_ready_at is None
    assert ask(client, repository, "send mail") == (["send_mail"], False)


def test_nothing_is_sent_without_a_key(client, google, settings):
    settings.GEMINI_API_KEY = ""
    repository = add_project()
    meaning.add(repository.pk)

    assert ask(client, repository, "send mail") == (["send_mail"], False)
    assert google.code == google.questions == []


def test_our_daily_limits_stop_before_google_does(client, google, monkeypatch):
    monkeypatch.setattr(meaning, "CODE_PER_DAY", 1)
    repository = add_project()
    meaning.add(repository.pk)
    assert google.code == []

    cache.clear()
    monkeypatch.setattr(meaning, "CODE_PER_DAY", 10)
    monkeypatch.setattr(meaning, "QUESTIONS_PER_DAY", 1)
    meaning.add(repository.pk)
    assert ask(client, repository, "sign in")[1]
    assert not ask(client, repository, "another session")[1]


def test_unfinished_work_continues_later_but_not_all_the_time(google, monkeypatch):
    started = []
    monkeypatch.setattr(
        meaning.threading, "Thread", lambda target, args, daemon: started.append(args) or Started()
    )
    repository = add_project()
    meaning.start_again_if_needed(repository)
    meaning.start_again_if_needed(repository)  # The same moment, with the same old data.
    repository.refresh_from_db()
    meaning.start_again_if_needed(repository)
    assert len(started) == 1

    repository.meaning_tried_at = timezone.now() - timedelta(hours=2)
    repository.save()
    meaning.start_again_if_needed(repository)
    assert len(started) == 2


class Started:
    def start(self):
        pass


def test_a_big_project_keeps_using_words(google, monkeypatch):
    monkeypatch.setattr(meaning, "GROUPS_PER_PROJECT", 1)
    meaning.add(add_project().pk)

    assert google.code == []
