"""Compare search by words, by meaning, and both together. Needs GEMINI_API_KEY.

Run from the backend folder: python -m benchmarks.search_quality
Only sends the public code of Starlette and Uvicorn.
"""

import importlib.util
import json
import os
import sys
from pathlib import Path

from code_search import CodeIndex, GeminiEmbedder, HybridIndex, MeaningIndex
from code_search.embeddings import EmbeddingError, QuotaReached
from code_search.groups import GROUP_CHARACTERS, group_chunks
from code_search.measure import Search, is_shown, measure, rank_files

QUESTIONS = Path("code_search/tests/questions")
SAVED = Path(".cache/embeddings.json")
SETS = {
    "": "Uses words from the code",
    "_own_words": "In a user's own words",
    "_exact_names": "Names a function",
}
GROUP_SIZES = (GROUP_CHARACTERS,)


class SavedEmbedder:
    """Keeps finished vectors on disk, so stopping halfway doesn't waste the free limit."""

    def __init__(self, embedder: GeminiEmbedder):
        self._embedder = embedder
        self.name = embedder.name
        self._vectors = json.loads(SAVED.read_text()) if SAVED.exists() else {}

    def embed_code(self, texts):
        missing = [text for text in texts if self._key(text) not in self._vectors]
        for start in range(0, len(missing), 5):
            part = missing[start : start + 5]
            for text, vector in zip(part, self._embedder.embed_code(part), strict=True):
                self._vectors[self._key(text)] = vector
            self._save()
        print(f"  {len(texts)} texts, {len(missing)} of them new", flush=True)
        return [self._vectors[self._key(text)] for text in texts]

    def embed_question(self, question):
        key = f"{self.name} question {question}"
        if key not in self._vectors:
            self._vectors[key] = self._embedder.embed_question(question)
            self._save()
        return self._vectors[key]

    def _key(self, text):
        return f"{self.name} {text}"

    def _save(self):
        SAVED.parent.mkdir(exist_ok=True)
        SAVED.write_text(json.dumps(self._vectors))


def main() -> int:
    embedder = SavedEmbedder(GeminiEmbedder(os.environ.get("GEMINI_API_KEY", "").strip()))
    lines = [
        "| Project | Questions | Search | First | In first five | On the page | Rank score |",
        "|---|---|---|---|---|---|---|",
    ]
    failed = False
    try:
        for size in GROUP_SIZES:
            for project in ("starlette", "uvicorn"):
                lines += compare(project, size, embedder)
    except QuotaReached:
        # Not a mistake in the code, so the run shouldn't look broken.
        print("::warning::Today's free AI limit is used up. Run this again tomorrow.")
        lines.append("\nNot finished, because today's free limit is used up.")
    except EmbeddingError as error:
        failed = True
        lines.append(f"\nStopped: {error}")
    report = "\n".join(lines)
    print(report)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(summary).write_text(f"## Search quality\n\n{report}\n")
    return int(failed)


def compare(project: str, size: int, embedder: SavedEmbedder) -> list[str]:
    print(f"{project}, groups of {size} characters", flush=True)
    words = CodeIndex.from_folder(Path(importlib.util.find_spec(project).origin).parent)
    groups = group_chunks(words.chunks, size)
    vectors = embedder.embed_code([group.text for group in groups])
    meaning = MeaningIndex(words, embedder, groups, vectors)
    searches: dict[str, Search] = {
        "Words": words,
        f"Meaning, groups of {size}": meaning,
        f"Meaning, named code first, groups of {size}": HybridIndex(words, meaning),
    }
    lines = []
    everything = []
    for suffix, label in [*SETS.items(), (None, "**All questions**")]:
        if suffix is None:
            questions = everything
        else:
            questions = json.loads((QUESTIONS / f"{project}{suffix}.json").read_text())
            everything += questions
        for name, search in searches.items():
            score = measure(questions, lambda q, search=search: rank_files(search, q))
            total = len(questions)
            shown = sum(is_shown(search, item) for item in questions)
            lines.append(
                f"| {project} | {label} | {name} | {score.first * total:.0f} of {total} "
                f"| {score.top_five * total:.0f} of {total} "
                f"| {shown} of {total} | {score.average_rank:.2f} |"
            )
    return lines


if __name__ == "__main__":
    sys.exit(main())
