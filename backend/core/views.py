import logging

from django.db import DatabaseError, connection
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

logger = logging.getLogger(__name__)


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request):
    """Report whether the API can reach its database."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        logger.exception("Health check could not reach the database")
        return Response(
            {
                "success": False,
                "error": {
                    "code": "database_unavailable",
                    "message": "The database is unavailable.",
                },
            },
            status=503,
        )
    return Response({"success": True, "data": {"status": "ok"}})


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def live(request):
    """Report that the API is running. Leaves the database alone, so it is free to sleep."""
    return Response({"success": True, "data": {"status": "ok"}})
