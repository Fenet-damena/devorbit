"""Turn text into numbers that are close together when the meaning is close.

The rest of the search only knows the Embedder interface, so another provider can replace Gemini.
"""

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator, Sequence
from typing import Protocol

from .chunks import Chunk

Vector = list[float]


class Embedder(Protocol):
    name: str  # Vectors from different names must never be compared.

    def embed_chunks(self, chunks: Sequence[Chunk]) -> list[Vector]: ...

    def embed_question(self, question: str) -> Vector: ...


class EmbeddingError(Exception):
    """Never contains the API key or the code that was sent."""


class QuotaReached(EmbeddingError):
    """The daily limit is used up, so trying again soon won't help."""


class GeminiEmbedder:
    """Google's gemini-embedding-2. On the free tier, Google may use what is sent to it."""

    MODEL = "gemini-embedding-2"
    URL = "https://generativelanguage.googleapis.com/v1beta/models"
    MAX_CHARACTERS = 16_000  # Safely under the limit of 8,192 tokens.
    BATCH_CHARACTERS = 30_000
    BATCH_SIZE = 25
    ATTEMPTS = 7

    def __init__(
        self,
        api_key: str,
        dimensions: int = 768,
        url: str = URL,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if not api_key:
            raise ValueError("An API key is required.")
        self._api_key = api_key
        self._dimensions = dimensions
        self._url = url
        self._sleep = sleep
        self.name = f"{self.MODEL}:{dimensions}"

    def embed_chunks(self, chunks: Sequence[Chunk]) -> list[Vector]:
        texts = [f"title: {_title(chunk)} | text: {chunk.text}" for chunk in chunks]
        return [vector for batch in self._batches(texts) for vector in self._embed(batch)]

    def embed_question(self, question: str) -> Vector:
        return self._embed([f"task: code retrieval | query: {question}"])[0]

    def _batches(self, texts: Sequence[str]) -> Iterator[list[str]]:
        batch: list[str] = []
        size = 0
        for text in texts:
            text = text[: self.MAX_CHARACTERS]
            if batch and (
                len(batch) == self.BATCH_SIZE or size + len(text) > self.BATCH_CHARACTERS
            ):
                yield batch
                batch, size = [], 0
            batch.append(text)
            size += len(text)
        if batch:
            yield batch

    def _embed(self, texts: list[str]) -> list[Vector]:
        model = f"models/{self.MODEL}"
        body = {
            "requests": [
                {
                    "model": model,
                    "content": {"parts": [{"text": text}]},
                    "output_dimensionality": self._dimensions,
                }
                for text in texts
            ]
        }
        answer = self._send(json.dumps(body).encode())
        try:
            vectors = [item["values"] for item in answer["embeddings"]]
        except (KeyError, TypeError):
            raise EmbeddingError("The answer had an unexpected shape.") from None
        if len(vectors) != len(texts) or any(len(v) != self._dimensions for v in vectors):
            raise EmbeddingError("The answer had the wrong number of values.")
        return vectors

    def _send(self, body: bytes) -> dict:
        request = urllib.request.Request(
            f"{self._url}/{self.MODEL}:batchEmbedContents",
            data=body,
            # A header, because addresses often end up in logs.
            headers={"Content-Type": "application/json", "x-goog-api-key": self._api_key},
        )
        problem = "no answer"
        for attempt in range(self.ATTEMPTS):
            if attempt:
                self._sleep(min(5 * 2**attempt, 65))
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    return json.load(response)
            except urllib.error.HTTPError as error:
                details = error.read(20_000).decode(errors="replace")
                if error.code == 429 and "PerDay" in details:
                    raise QuotaReached("The daily limit is used up.") from None
                if error.code != 429 and error.code < 500:
                    raise EmbeddingError(f"The request was refused ({error.code}).") from None
                problem = f"status {error.code}"
            except (OSError, json.JSONDecodeError):
                problem = "no usable answer"
        raise EmbeddingError(f"Gave up after {self.ATTEMPTS} attempts: {problem}.")


def _title(chunk: Chunk) -> str:
    return f"{chunk.path} {chunk.name}".strip()
