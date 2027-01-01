from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from core.errors import error_response
from core.limits import count_attempt

from . import indexing, meaning
from .models import Repository
from .search import search
from .serializers import (
    AddRepositorySerializer,
    QuestionSerializer,
    RepositorySerializer,
    result_data,
)

HOUR = 60 * 60
PROJECTS_PER_USER = 3
PROJECTS_IN_TOTAL = 100  # Keeps the free database from filling up.
DOWNLOADS_PER_USER = 10
DOWNLOADS_IN_TOTAL = 40
QUESTIONS_PER_MINUTE = 30
RESULTS = 8


def own_repositories(request):
    """The only way these views reach repositories, so nobody sees someone else's."""
    repositories = Repository.objects.filter(owner=request.user)
    indexing.stop_abandoned(repositories)
    return repositories


def own_repository(request, pk):
    return get_object_or_404(own_repositories(request), pk=pk)


def count_download(request):
    count_attempt("download-user", str(request.user.pk), DOWNLOADS_PER_USER, HOUR)
    count_attempt("download-all", "", DOWNLOADS_IN_TOTAL, HOUR)


def repository_response(repository, status=200):
    data = {"repository": RepositorySerializer(repository).data}
    return Response({"success": True, "data": data}, status=status)


class RepositoryListView(APIView):
    def get(self, request):
        repositories = RepositorySerializer(own_repositories(request), many=True).data
        data = {"repositories": repositories, "uses_ai": meaning.is_enabled()}
        return Response({"success": True, "data": data})

    def post(self, request):
        serializer = AddRepositorySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        github_owner, github_name = serializer.validated_data["link"]
        own = own_repositories(request)
        if own.filter(github_owner__iexact=github_owner, github_name__iexact=github_name).exists():
            return self._already_added(request)
        if own.count() >= PROJECTS_PER_USER:
            return error_response(
                request,
                "project_limit",
                f"You can have {PROJECTS_PER_USER} projects. Remove one to add another.",
                status=400,
            )
        if Repository.objects.count() >= PROJECTS_IN_TOTAL:
            return error_response(
                request, "demo_full", "The demo has no space for new projects now.", status=503
            )
        count_download(request)
        try:
            with transaction.atomic():
                repository = Repository.objects.create(
                    owner=request.user,
                    github_owner=github_owner,
                    github_name=github_name,
                    started_at=timezone.now(),
                )
        except IntegrityError:
            return self._already_added(request)
        indexing.start(repository)
        return repository_response(repository, status=201)

    def _already_added(self, request):
        return error_response(
            request, "already_added", "You already added this project.", status=400
        )


class RepositoryView(APIView):
    def get(self, request, pk):
        return repository_response(own_repository(request, pk))

    def delete(self, request, pk):
        own_repository(request, pk).delete()
        return Response({"success": True, "data": {}})


class IndexView(APIView):
    def post(self, request, pk):
        """Try again, or read the newest code."""
        repository = own_repository(request, pk)
        if repository.status == Repository.Status.INDEXING:
            return repository_response(repository)
        count_download(request)
        repository.status = Repository.Status.INDEXING
        repository.problem = ""
        repository.started_at = timezone.now()
        repository.save(update_fields=["status", "problem", "started_at", "updated_at"])
        indexing.start(repository)
        return repository_response(repository)


class SearchView(APIView):
    def post(self, request, pk):
        repository = own_repository(request, pk)
        serializer = QuestionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        count_attempt("question", str(request.user.pk), QUESTIONS_PER_MINUTE, 60)
        if repository.status != Repository.Status.READY:
            return error_response(
                request, "not_ready", "This project isn't ready to search yet.", status=409
            )
        meaning.start_again_if_needed(repository)
        results, by_meaning = search(repository, serializer.validated_data["question"], RESULTS)
        data = {
            "results": [result_data(repository, result) for result in results],
            "by_meaning": by_meaning,
        }
        return Response({"success": True, "data": data})
