import pytest
from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError

User = get_user_model()
pytestmark = pytest.mark.django_db


def test_password_is_hashed():
    user = User.objects.create_user("dev@example.com", "a-long-test-phrase")

    assert user.password != "a-long-test-phrase"
    assert user.check_password("a-long-test-phrase")
    assert not user.is_staff


def test_login_ignores_email_case():
    user = User.objects.create_user("Dev@Example.com", "a-long-test-phrase")

    assert user.email == "dev@example.com"
    assert authenticate(username="DEV@example.com", password="a-long-test-phrase") == user


def test_duplicate_email_is_rejected():
    User.objects.create_user("dev@example.com", "a-long-test-phrase")

    with pytest.raises(IntegrityError):
        User.objects.create_user("DEV@example.com", "a-long-test-phrase")


def test_email_is_required():
    with pytest.raises(ValueError):
        User.objects.create_user("", "a-long-test-phrase")


def test_admin_user_pages_load(admin_client):
    assert admin_client.get("/admin/accounts/user/").status_code == 200
    assert admin_client.get("/admin/accounts/user/add/").status_code == 200
