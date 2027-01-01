import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from code_search import (
    CodeIndex,
    GeminiEmbedder,
    HybridIndex,
    MeaningIndex,
    SourceFile,
    split_file,
)
from code_search.embeddings import EmbeddingError, QuotaReached
from code_search.groups import Group, group_chunks

KEY = "test-key-not-real"
CODE = "def shrink(data): ...\n\ndef greet(name): ...\n\ndef send_mail(name): ...\n"


class FakeEmbedder:
    """Knows that "compress" means shrink and "hello" means greet."""

    name = "fake"
    meanings = {"shrink": [1, 0, 0], "compress": [9, 1, 0], "greet": [0, 1, 0], "hello": [1, 9, 0]}

    def embed_code(self, texts):
        names = [text.split(" | ")[0].split()[-1] for text in texts]
        return [self.meanings.get(name, [0, 0, 1]) for name in names]

    def embed_question(self, question):
        return self.meanings.get(question, [0, 0, 1])


def meaning_index(words, embedder):
    groups = [Group((chunk,)) for chunk in words.chunks]
    return MeaningIndex(words, embedder, groups, embedder.embed_code([g.text for g in groups]))


def indexes():
    words = CodeIndex(split_file(SourceFile("a.py", CODE)))
    return words, meaning_index(words, FakeEmbedder())


def test_meaning_finds_what_words_cannot():
    words, meaning = indexes()

    assert words.search("compress") == []
    assert meaning.search("compress")[0].chunk.name == "shrink"
    assert HybridIndex(words, meaning).search("compress")[0].chunk.name == "shrink"


def test_meaning_has_the_stronger_vote_but_words_still_count():
    class PointsAtShrink(FakeEmbedder):
        def embed_question(self, question):
            return [9, 1, 0]  # Order by meaning: shrink, greet, send_mail.

    words, _ = indexes()
    embedder = PointsAtShrink()
    meaning = meaning_index(words, embedder)

    def order(votes):
        results = HybridIndex(words, meaning, votes).search("send mail")
        return [result.chunk.name for result in results]

    assert order(0.001)[0] == "send_mail"
    assert order(1000) == ["shrink", "greet", "send_mail"]


def test_a_result_shows_which_words_matched():
    words, meaning = indexes()

    best = HybridIndex(words, meaning).search("greet")[0]
    assert best.chunk.name == "greet"
    assert best.matched == ("greet",)


def test_words_take_over_when_the_ai_service_is_down():
    class Down(FakeEmbedder):
        def embed_question(self, question):
            raise EmbeddingError("no answer")

    words, _ = indexes()
    embedder = Down()
    meaning = meaning_index(words, embedder)

    assert HybridIndex(words, meaning).search("send mail")[0].chunk.name == "send_mail"


def test_every_group_needs_a_vector():
    words, _ = indexes()
    with pytest.raises(ValueError):
        MeaningIndex(words, FakeEmbedder(), group_chunks(words.chunks), [])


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
    groups = group_chunks(split_file(SourceFile("a.py", CODE)), size=1)
    assert len(gemini(google).embed_code([group.text for group in groups])) == len(groups)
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
    vectors = gemini(google).embed_code([f"text {n}" for n in range(60)])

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
    assert len(google.seen) == 7


def test_neighbours_are_grouped_without_mixing_files_or_including_tests():
    chunks = [
        *split_file(SourceFile("a.py", CODE)),
        *split_file(SourceFile("b.py", "def other(): ...")),
        *split_file(SourceFile("tests/test_a.py", "def test_it(): ...")),
    ]
    names = [[chunk.name for chunk in group.chunks] for group in group_chunks(chunks, size=45)]

    assert names == [["shrink", "greet"], ["send_mail"], ["other"]]


def test_inside_a_group_the_piece_with_matching_words_comes_first():
    words = CodeIndex(split_file(SourceFile("a.py", CODE)))
    groups = group_chunks(words.chunks)
    meaning = MeaningIndex(words, FakeEmbedder(), groups, [[1, 0, 0]])

    assert len(groups) == 1
    assert meaning.search("send mail")[0].chunk.name == "send_mail"


def test_one_big_group_does_not_fill_the_page():
    big = "\n".join(f"def part{n}(): ..." for n in range(9))
    words = CodeIndex(
        [*split_file(SourceFile("big.py", big)), *split_file(SourceFile("b.py", CODE))]
    )
    groups = group_chunks(words.chunks)
    meaning = MeaningIndex(words, FakeEmbedder(), groups, [[1, 0, 0], [0.9, 0.1, 0]])

    paths = [result.chunk.path for result in meaning.search("compress", 4)]
    assert paths == ["big.py", "big.py", "b.py", "b.py"]


@pytest.mark.parametrize("question", ["why is send_mail slow", "send_mail()", "SEND_MAIL fails"])
def test_code_named_in_the_question_comes_first(question):
    class PointsAtShrink(FakeEmbedder):
        def embed_question(self, question):
            return [1, 0, 0]

    words, _ = indexes()
    results = HybridIndex(words, meaning_index(words, PointsAtShrink()), 1000).search(question)
    assert results[0].chunk.name == "send_mail"
