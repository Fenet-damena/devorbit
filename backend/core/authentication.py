from rest_framework import authentication


class SessionAuthentication(authentication.SessionAuthentication):
    """Django sessions, answering 401 instead of 403 when nobody is logged in."""

    def authenticate_header(self, request):
        return "Session"
