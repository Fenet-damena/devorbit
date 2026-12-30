from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError, transaction
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.errors import error_response

from . import limits
from .models import User
from .serializers import LoginSerializer, RegisterSerializer, UserSerializer


def user_response(user, status=200):
    return Response({"success": True, "data": {"user": UserSerializer(user).data}}, status=status)


class PublicView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class CsrfView(PublicView):
    def get(self, request):
        return Response({"success": True, "data": {"csrf_token": get_token(request)}})


# REST framework only checks forged requests for logged-in users, so ask for it here.
@method_decorator(csrf_protect, name="dispatch")
class RegisterView(PublicView):
    def post(self, request):
        limits.count_registration(request)
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                user = User.objects.create_user(**serializer.validated_data)
        except IntegrityError:
            return error_response(
                request,
                "registration_failed",
                "We couldn't create this account. If you already have one, log in instead.",
                status=400,
            )
        login(request._request, user)
        return user_response(user, status=201)


@method_decorator(csrf_protect, name="dispatch")
class LoginView(PublicView):
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        limits.count_login(request, email)
        user = authenticate(
            request._request, username=email, password=serializer.validated_data["password"]
        )
        if user is None:
            return error_response(
                request, "login_failed", "The email or password is incorrect.", status=400
            )
        limits.clear_login(email)
        login(request._request, user)
        return user_response(user)


class LogoutView(APIView):
    def post(self, request):
        logout(request._request)
        return Response({"success": True, "data": {}})


class MeView(APIView):
    def get(self, request):
        return user_response(request.user)
