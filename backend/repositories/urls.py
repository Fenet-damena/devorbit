from django.urls import path

from . import views

urlpatterns = [
    path("repositories", views.RepositoryListView.as_view(), name="repositories"),
    path("repositories/<int:pk>", views.RepositoryView.as_view(), name="repository"),
    path("repositories/<int:pk>/index", views.IndexView.as_view(), name="repository-index"),
    path("repositories/<int:pk>/search", views.SearchView.as_view(), name="repository-search"),
]
