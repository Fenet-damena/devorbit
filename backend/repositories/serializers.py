from textwrap import dedent
from urllib.parse import quote

from rest_framework import serializers

from . import github, meaning
from .models import Repository

PROBLEMS = {
    "not_found": "GitHub has no public project with this name. Check the spelling, or whether it "
    "is private.",
    "too_large": "This project is too big for now. Try a smaller one.",
    "no_python": "This project has no Python code that we can read.",
    "github_unavailable": "GitHub didn't answer. Try again in a few minutes.",
    "bad_archive": "The download from GitHub was damaged. Try again.",
    "unreadable": "We couldn't read this project safely.",
    "interrupted": "The server restarted before this was finished. Try again.",
}


class RepositorySerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="__str__")
    problem = serializers.SerializerMethodField()
    by_meaning = serializers.SerializerMethodField()

    class Meta:
        model = Repository
        fields = [
            "id",
            "full_name",
            "status",
            "problem",
            "commit",
            "file_count",
            "skipped_count",
            "indexed_at",
            "by_meaning",
        ]

    def get_by_meaning(self, repository):
        return meaning.is_enabled() and repository.meaning_ready_at is not None

    def get_problem(self, repository):
        if not repository.problem:
            return ""
        return PROBLEMS.get(repository.problem, "Something went wrong. Try again.")


class AddRepositorySerializer(serializers.Serializer):
    link = serializers.CharField(max_length=300)

    def validate_link(self, link):
        parsed = github.parse_link(link)
        if parsed is None:
            raise serializers.ValidationError(
                "Paste a GitHub link, like https://github.com/encode/starlette."
            )
        return parsed


class QuestionSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=500)


SHOWN_LINES = 40


def result_data(repository: Repository, result) -> dict:
    chunk = result.chunk
    lines = dedent(chunk.text).split("\n")
    path = quote(chunk.path)
    return {
        "path": chunk.path,
        "name": chunk.name,
        "kind": chunk.kind,
        "start_line": chunk.start_line,
        "end_line": chunk.end_line,
        "code": "\n".join(line[:300] for line in lines[:SHOWN_LINES]),
        "hidden_lines": max(0, len(lines) - SHOWN_LINES),
        "matched": result.matched,
        "link": f"https://github.com/{repository}/blob/{quote(repository.commit or 'HEAD')}/{path}"
        f"#L{chunk.start_line}-L{chunk.end_line}",
    }
