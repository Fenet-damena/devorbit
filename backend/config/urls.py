from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("api/v1/", include("core.urls")),
    path("api/v1/auth/", include("accounts.urls")),
]

# The admin login has no attempt limit, so it only exists on developers' computers.
if settings.DEBUG:
    urlpatterns.append(path("admin/", admin.site.urls))
