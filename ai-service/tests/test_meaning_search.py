import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.code_search import (
    CodeIndex,
    GeminiEmbedder,
    HybridIndex,
    MeaningIndex,
    SourceFile,
    split_file,
)
from app.code_search.embeddings import EmbeddingError, QuotaReached

KEY = "test-key-not-real"
CODE = "def shrink(data): ...\n\ndef greet(name): ...\n\ndef send_mail(name): ...\n"


class FakeEmbedder:
    """Knows that "compress" means shrink and "hello" means greet."""

    name = "fake"
    meanings = {"shrink": [1, 0, 0], "compress": [9, 1, 0], "greet": [0, 1, 0], "hello": [1, 9, 0]}

    def embed_chunks(self, chunks):
        return [self.meanings.get(chunk.name, [0, 0, 1]) for chunk in chunks]

    def embed_question(self, question):
        return self.meanings.get(question, [0, 0, 1])


def indexes():
    words = CodeIndex(split_file(SourceFile("a.py", CODE)))
    embedder = FakeEmbedder()
    return words, MeaningIndex(words, embedder, embedder.embed_chunks(words.chunks))


def test_meaning_finds_what_words_cannot():
    words, meaning = indexes()

    assert words.search("compress") == []
    assert meaning.search("compress")[0].chunk.name == "shrink"
    assert HybridIndex(words, meaning).search("compress")[0].chunk.name == "shrink"


@pytest.mark.parametrize(
    "question",
    ["why does send_mail fail", "send_mail() is slow", "SEND_MAIL"],
)
def test_code_named_in_the_question_comes_first(question):
    class Wrong(FakeEmbedder):
        def embed_question(self, question):
            return [1, 0, 0]  # Always points at shrink.

    words, _ = indexes()
    embedder = Wrong()
    meaning = MeaningIndex(words, embedder, embedder.embed_chunks(words.chunks))

    names = [result.chunk.name for result in HybridIndex(words, meaning).search(question)]
    assert names == ["send_mail", "shrink", "greet"]


def test_ordinary_words_do_not_count_as_names():
    words, meaning = indexes()

    # "greet" is an everyday word here, so meaning decides.
    result = HybridIndex(words, meaning).search("please greet and compress")
    assert result == meaning.search("please greet and compress")


def test_words_take_over_when_the_ai_service_is_down():
    class Down(FakeEmbedder):
        def embed_question(self, question):
            raise EmbeddingError("no answer")

    words, _ = indexes()
    embedder = Down()
    meaning = MeaningIndex(words, embedder, embedder.embed_chunks(words.chunks))

    assert HybridIndex(words, meaning).search("send mail")[0].chunk.name == "send_mail"


def test_every_chunk_needs_a_vector():
    words, _ = indexes()
    with pytest.raises(ValueError):
        MeaningIndex(words, FakeEmbedder(), [[1, 0, 0]])


@pytest.fixture
def google():
    """A small stand-in for Google that answers with whatever the test prepared."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            server.seen.append((self.path, self.headers["x-goog-api-key"], body))
            status, answer = server.answers.pop(0) if server.answers else (200, None)
            if answer is None:
                answer = {"embeddings": [{"values": [1.0, 0.0]} for _ in body["requests"]]}
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps(answer).encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.seen, server.answers = [], []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def gemini(server, waits=None):
    url = f"http://127.0.0.1:{server.server_port}"
    waits = [] if waits is None else waits
    return GeminiEmbedder(KEY, dimensions=2, url=url, sleep=waits.append)


def test_gemini_gets_the_right_request(google):
    chunks = split_file(SourceFile("a.py", CODE))
    assert len(gemini(google).embed_chunks(chunks)) == len(chunks)
    gemini(google).embed_question("why?")

    path, key, body = google.seen[0]
    assert path == "/gemini-embedding-2:batchEmbedContents"
    assert KEY not in path
    assert key == KEY
    assert body["requests"][0]["output_dimensionality"] == 2
    text = body["requests"][0]["content"]["parts"][0]["text"]
    assert text == "title: a.py shrink | text: def shrink(data): ..."
    question = google.seen[1][2]["requests"][0]["content"]["parts"][0]["text"]
    assert question == "task: code retrieval | query: why?"


def test_many_chunks_are_sent_in_parts_and_keep_their_order(google):
    code = "\n".join(f"def f{n}(): ..." for n in range(60))
    vectors = gemini(google).embed_chunks(split_file(SourceFile("a.py", code)))

    assert len(vectors) == 60
    assert [len(body["requests"]) for _, _, body in google.seen] == [25, 25, 10]


def test_a_busy_service_is_tried_again(google):
    google.answers = [(429, {}), (503, {})]
    waits = []

    assert gemini(google, waits).embed_question("why?") == [1.0, 0.0]
    assert waits == [10, 20]


def test_a_used_up_daily_limit_stops_at_once(google):
    google.answers = [(429, {"error": {"quotaId": "EmbedRequestsPerDayPerProject-FreeTier"}})]

    with pytest.raises(QuotaReached):
        gemini(google).embed_question("why?")
    assert len(google.seen) == 1


@pytest.mark.parametrize(
    "answer",
    [
        (400, {"error": f"bad key {KEY}"}),
        (200, {"unexpected": True}),
        (200, {"embeddings": []}),
        (200, {"embeddings": [{"values": [1.0]}]}),
    ],
)
def test_bad_answers_give_an_error_without_the_key_or_the_question(google, answer):
    google.answers = [answer]

    with pytest.raises(EmbeddingError) as error:
        gemini(google).embed_question("private question")
    assert KEY not in str(error.value)
    assert "private" not in str(error.value)


def test_it_gives_up_in_the_end(google):
    google.answers = [(503, {})] * 20

    with pytest.raises(EmbeddingError, match="Gave up"):
        gemini(google).embed_question("why?")
    assert len(google.seen) == GeminiEmbedder.ATTEMPTS
