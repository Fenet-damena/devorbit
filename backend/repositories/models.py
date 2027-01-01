from django.conf import settings
from django.db import models
from django.db.models.functions import Lower


class Repository(models.Model):
    """A public GitHub project that one user added."""

    class Status(models.TextChoices):
        INDEXING = "indexing"
        READY = "ready"
        FAILED = "failed"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="repositories"
    )
    github_owner = models.CharField(max_length=39)
    github_name = models.CharField(max_length=100)
    status = models.CharField(max_length=10, choices=Status, default=Status.INDEXING)
    problem = models.CharField(max_length=30, blank=True)
    commit = models.CharField(max_length=64, blank=True)
    file_count = models.PositiveIntegerField(default=0)
    skipped_count = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField()
    indexed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                "owner",
                Lower("github_owner"),
                Lower("github_name"),
                name="one_copy_of_a_project_per_user",
            )
        ]

    def __str__(self):
        return f"{self.github_owner}/{self.github_name}"


class CodeChunk(models.Model):
    """A function, method, class, or the remaining lines of a file."""

    repository = models.ForeignKey(Repository, on_delete=models.CASCADE, related_name="chunks")
    path = models.CharField(max_length=300)
    kind = models.CharField(max_length=10)
    name = models.TextField(blank=True)
    start_line = models.PositiveIntegerField()
    end_line = models.PositiveIntegerField()
    text = models.TextField()
    docstring = models.TextField(blank=True)
    content_hash = models.CharField(max_length=64)

    def __str__(self):
        return f"{self.path}:{self.start_line} {self.name}"
