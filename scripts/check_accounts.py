"""Check accounts from start to finish through the website. Uses only the standard library.

Usage: python scripts/check_accounts.py http://localhost:3000 [owner/project]
With a GitHub project, also check that it can be added, searched and removed.
"""

import http.cookiejar
import json
import secrets
import sys
import time
import urllib.error
import urllib.request

BASE = sys.argv[1].rstrip("/")


class Browser:
    def __init__(self):
        jar = urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        self.opener = urllib.request.build_opener(jar)

    def send(self, path, data=None, token=None, method=None):
        headers = {"Origin": BASE}
        if data is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(data).encode()
        if token:
            headers["X-CSRFToken"] = token
        request = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=20) as response:
                return response.status, response.geturl(), response.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.geturl(), error.read().decode()

    def change(self, path, data, method="POST"):
        token = json.loads(self.send("/api/v1/auth/csrf")[2])["data"]["csrf_token"]
        status, _, body = self.send(f"/api/v1/{path}", data, token, method)
        return status, json.loads(body)

    def post(self, path, data):
        return self.change(f"auth/{path}", data)[0]


def check(name, actual, expected):
    if actual != expected:
        sys.exit(f"FAILED {name}: expected {expected}, got {actual}")
    print(f"ok  {name}")


login = {"email": f"check-{secrets.token_hex(6)}@example.com", "password": secrets.token_urlsafe(16)}
user, stranger = Browser(), Browser()

check("signed-out visitor is sent to login", user.send("/dashboard")[1], f"{BASE}/login")
check("request without a token is refused", user.send("/api/v1/auth/login", login)[0], 403)
check("register", user.post("register", login), 201)
status, url, page = user.send("/dashboard")
check("dashboard opens", (status, url), (200, f"{BASE}/dashboard"))
check("dashboard shows the user", login["email"] in page, True)
check("stranger can't see the dashboard", stranger.send("/dashboard")[1], f"{BASE}/login")
check("log out", user.post("logout", {}), 200)
check("dashboard is closed after logout", user.send("/dashboard")[1], f"{BASE}/login")
check("wrong password is refused", user.post("login", {**login, "password": "wrong"}), 400)
check("log in", user.post("login", login), 200)

if len(sys.argv) > 2:
    status, body = user.change("repositories", {"link": sys.argv[2]})
    check("add a project", status, 201)
    project = f"repositories/{body['data']['repository']['id']}"
    for _ in range(60):
        saved = json.loads(user.send(f"/api/v1/{project}")[2])["data"]["repository"]
        if saved["status"] != "indexing":
            break
        time.sleep(2)
    check("project is ready", (saved["status"], saved["problem"]), ("ready", ""))
    status, body = user.change(f"{project}/search", {"question": "signature"})
    check("search finds code", (status, bool(body["data"]["results"])), (200, True))
    check("stranger can't see the project", stranger.send(f"/api/v1/{project}")[0], 401)
    check("remove the project", user.change(project, {}, "DELETE")[0], 200)
