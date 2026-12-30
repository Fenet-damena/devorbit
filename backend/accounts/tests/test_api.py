import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from accounts import limits

User = get_user_model()
pytestmark = pytest.mark.django_db

AUTH = "/api/v1/auth"
PASSWORD = "orbit-lantern-42"


def post(client, path, data=None, **extra):
    return client.post(f"{AUTH}/{path}", data or {}, content_type="application/json", **extra)


def register(client, email="dev@example.com", password=PASSWORD, **extra):
    return post(client, "register", {"email": email, "password": password, **extra})


def test_register_logs_in_and_never_returns_the_password(client):
    response = register(client, email="Dev@Example.com", full_name="Dev One")

    assert response.status_code == 201
    user = response.json()["data"]["user"]
    assert user["email"] == "dev@example.com"
    assert set(user) == {"id", "email", "full_name", "created_at"}
    assert client.get(f"{AUTH}/me").json()["data"]["user"] == user


def test_register_cannot_grant_admin_rights(client):
    register(client, is_staff=True, is_superuser=True)

    user = User.objects.get()
    assert not user.is_staff
    assert not user.is_superuser


@pytest.mark.parametrize("password", ["short", "password123", "123456789012", "dev@example.com"])
def test_weak_passwords_are_rejected(client, password):
    response = register(client, password=password)

    assert response.status_code == 400
    assert "password" in response.json()["error"]["details"]
    assert not User.objects.exists()


def test_invalid_email_is_rejected(client):
    response = register(client, email="not-an-email")

    assert response.status_code == 400
    assert "email" in response.json()["error"]["details"]


def test_duplicate_registration_does_not_touch_the_first_account(client):
    register(client)
    other = Client()
    response = register(other, email="DEV@example.com", password="another-phrase-77")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "registration_failed"
    assert other.get(f"{AUTH}/me").status_code == 401
    assert User.objects.get().check_password(PASSWORD)


def test_login_and_logout(client):
    User.objects.create_user("dev@example.com", PASSWORD)

    assert (
        post(client, "login", {"email": "DEV@example.com", "password": PASSWORD}).status_code == 200
    )
    old_session = client.cookies["sessionid"].value
    assert client.get(f"{AUTH}/me").status_code == 200
    assert post(client, "logout").status_code == 200
    assert client.get(f"{AUTH}/me").status_code == 401

    client.cookies["sessionid"] = old_session
    assert client.get(f"{AUTH}/me").status_code == 401


def test_login_errors_are_the_same_for_wrong_email_password_and_disabled(client):
    User.objects.create_user("dev@example.com", PASSWORD)
    User.objects.create_user("off@example.com", PASSWORD, is_active=False)

    errors = []
    for email, password in [
        ("dev@example.com", "wrong-password"),
        ("nobody@example.com", PASSWORD),
        ("off@example.com", PASSWORD),
    ]:
        response = post(client, "login", {"email": email, "password": password})
        assert response.status_code == 400
        error = response.json()["error"]
        error.pop("request_id")
        errors.append(error)

    assert errors[0] == errors[1] == errors[2]


def test_two_users_each_see_only_themselves():
    first, second = Client(), Client()
    register(first, email="one@example.com")
    register(second, email="two@example.com")

    assert first.get(f"{AUTH}/me").json()["data"]["user"]["email"] == "one@example.com"
    assert second.get(f"{AUTH}/me").json()["data"]["user"]["email"] == "two@example.com"


def test_private_endpoints_need_a_login(client):
    assert client.get(f"{AUTH}/me").status_code == 401
    assert post(client, "logout").status_code == 401


def test_forged_requests_are_rejected():
    client = Client(enforce_csrf_checks=True)
    credentials = {"email": "dev@example.com", "password": PASSWORD}

    for path in ("register", "login"):
        response = post(client, path, credentials)
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "csrf_failed"

    token = client.get(f"{AUTH}/csrf").json()["data"]["csrf_token"]
    assert post(client, "register", credentials, headers={"X-CSRFToken": token}).status_code == 201
    assert post(client, "logout").status_code == 403


def test_guessing_one_account_is_limited_even_from_many_addresses(client, settings):
    settings.TRUSTED_PROXY_COUNT = 1
    User.objects.create_user("dev@example.com", PASSWORD)

    def attempt(number, password):
        return post(
            client,
            "login",
            {"email": "dev@example.com", "password": password},
            headers={"X-Forwarded-For": f"203.0.113.{number}"},
        )

    for number in range(limits.LOGIN_PER_ACCOUNT):
        assert attempt(number, "wrong-password").status_code == 400
    assert attempt(200, PASSWORD).status_code == 429


def test_guessing_many_accounts_from_one_address_is_limited(client, monkeypatch):
    monkeypatch.setattr(limits, "LOGIN_PER_ADDRESS", 3)

    codes = [
        post(client, "login", {"email": f"u{n}@example.com", "password": "x"}).status_code
        for n in range(4)
    ]
    assert codes == [400, 400, 400, 429]


def test_registration_is_limited(client, monkeypatch):
    monkeypatch.setattr(limits, "REGISTER_PER_ADDRESS", 2)

    codes = [register(client, email=f"u{n}@example.com").status_code for n in range(3)]
    assert codes == [201, 201, 429]


def test_successful_login_clears_failed_attempts(client):
    User.objects.create_user("dev@example.com", PASSWORD)
    for _ in range(3):
        for _ in range(limits.LOGIN_PER_ACCOUNT - 1):
            post(client, "login", {"email": "dev@example.com", "password": "wrong"})
        response = post(client, "login", {"email": "dev@example.com", "password": PASSWORD})
        assert response.status_code == 200


def test_a_faked_address_does_not_avoid_the_limit(client, monkeypatch):
    monkeypatch.setattr(limits, "LOGIN_PER_ADDRESS", 3)

    codes = [
        post(
            client,
            "login",
            {"email": f"u{n}@example.com", "password": "x"},
            headers={"X-Forwarded-For": f"203.0.113.{n}"},
        ).status_code
        for n in range(4)
    ]
    assert codes == [400, 400, 400, 429]


def test_address_ignores_entries_a_visitor_added(rf, settings):
    settings.TRUSTED_PROXY_COUNT = 1
    request = rf.get("/", headers={"X-Forwarded-For": "1.1.1.1, 203.0.113.9"})

    assert limits.client_address(request) == "203.0.113.9"


def test_api_answers_are_never_cached(client):
    register(client)
    response = client.get(f"{AUTH}/me")

    assert response["Cache-Control"] == "no-store"
    assert response["X-Request-ID"]


def test_errors_include_a_request_id(client):
    response = client.get(f"{AUTH}/me")

    assert response.json()["error"]["request_id"] == response["X-Request-ID"]
