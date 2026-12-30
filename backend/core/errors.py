from django.http import JsonResponse
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


def error_body(request, code, message, details=None):
    error = {"code": code, "message": message, "request_id": getattr(request, "request_id", None)}
    if details:
        error["details"] = details
    return {"success": False, "error": error}


def exception_handler(exc, context):
    """Give every API error the same shape."""
    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, exceptions.ValidationError):
        code, message, details = "invalid_input", "Please check the form.", response.data
    else:
        code = exc.get_codes() if isinstance(exc, exceptions.APIException) else "not_found"
        message = response.data.get("detail", "Something went wrong.")
        details = None
    response.data = error_body(context["request"], code, message, details)
    return response


def csrf_failure(request, reason=""):
    return JsonResponse(
        error_body(request, "csrf_failed", "Please reload the page and try again."), status=403
    )


def error_response(request, code, message, status, headers=None):
    return Response(error_body(request, code, message), status=status, headers=headers)
