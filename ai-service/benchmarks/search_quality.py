"""Compare search by words, by meaning, and both together. Needs GEMINI_API_KEY.

Run from the ai-service folder: python -m benchmarks.search_quality
Only sends the public code of Starlette and Uvicorn.
"""

import importlib.util
import json
import os
import sys
from pathlib import Path

from app.code_search import CodeIndex, GeminiEmbedder, HybridIndex, MeaningIndex
from app.code_search.embeddings import EmbeddingError, QuotaReached
from app.code_search.measure import Search, measure, rank_files

QUESTIONS = Path("tests/search_questions")
SAVED = Path(".cache/embeddings.json")
SETS = {
    "": "Uses words from the code",
    "_own_words": "In a user's own words",
    "_exact_names": "Names a function",
}


class SavedEmbedder:
    """Keeps finished vectors on disk, so stopping halfway doesn't waste the free limit."""

    def __init__(self, embedder: GeminiEmbedder):
        self._embedder = embedder
        self.name = embedder.name
        self._vectors = json.loads(SAVED.read_text()) if SAVED.exists() else {}

    def embed_chunks(self, chunks):
        missing = [chunk for chunk in chunks if self._key(chunk) not in self._vectors]
        for start in range(0, len(missing), 25):
            part = missing[start : start + 25]
            for chunk, vector in zip(part, self._embedder.embed_chunks(part), strict=True):
                self._vectors[self._key(chunk)] = vector
            self._save()
            print(f"  {start + len(part)} of {len(missing)} pieces done", flush=True)
        return [self._vectors[self._key(chunk)] for chunk in chunks]

    def embed_question(self, question):
        key = f"{self.name} question {question}"
        if key not in self._vectors:
            self._vectors[key] = self._embedder.embed_question(question)
            self._save()
        return self._vectors[key]

    def _key(self, chunk):
        return f"{self.name} {chunk.path} {chunk.content_hash}"

    def _save(self):
        SAVED.parent.mkdir(exist_ok=True)
        SAVED.write_text(json.dumps(self._vectors))


def main() -> int:
    embedder = SavedEmbedder(GeminiEmbedder(os.environ.get("GEMINI_API_KEY", "").strip()))
    lines = [
        "| Project | Questions | Search | First | In first five | Average rank score |",
        "|---|---|---|---|---|---|",
    ]
    failed = False
    for project in ("starlette", "uvicorn"):
        print(project, flush=True)
        words = CodeIndex.from_folder(Path(importlib.util.find_spec(project).origin).parent)
        try:
            meaning = MeaningIndex(words, embedder, embedder.embed_chunks(words.chunks))
            searches: dict[str, Search] = {
                "Words": words,
                "Meaning": meaning,
                "Both, meaning has 1 vote": HybridIndex(words, meaning, 1),
                "Both, meaning has 3 votes (used)": HybridIndex(words, meaning),
                "Both, meaning has 10 votes": HybridIndex(words, meaning, 10),
            }
            everything = []
            for suffix, label in [*SETS.items(), (None, "**All questions**")]:
                if suffix is None:
                    questions = everything
                else:
                    file = QUESTIONS / f"{project}{suffix}.json"
                    questions = json.loads(file.read_text())
                    everything += questions
                for name, search in searches.items():
                    score = measure(questions, lambda q, search=search: rank_files(search, q))
                    total = len(questions)
                    lines.append(
                        f"| {project} | {label} | {name} | {score.first * total:.0f} of {total} "
                        f"| {score.top_five * total:.0f} of {total} | {score.average_rank:.2f} |"
                    )
                    print(f"  {label} / {name} missed: {list(score.missed)}", flush=True)
        except QuotaReached:
            # Not a mistake in the code, so the run shouldn't look broken.
            print("::warning::Today's free AI limit is used up. Run this again tomorrow.")
            lines.append(f"\n{project}: not finished, today's free limit is used up")
            break
        except EmbeddingError as error:
            failed = True
            lines.append(f"\n{project} stopped: {error}")
    report = "\n".join(lines)
    print(report)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(summary).write_text(f"## Search quality\n\n{report}\n")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
