import os
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "https://member-check-in-9.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="session")
def api():
    return API


@pytest.fixture(scope="session")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    return sess


# The preview backend and a freshly seeded local database were created with
# different passwords (seed.py's defaults vs. the preview accounts). Try the
# preview password first, then the seed default, so the same suite runs against
# either target without editing.
SEED_FALLBACKS = ["Hyperfit#1", "Hyperfit9#"]


def _login(sess, email, password):
    attempts = [password] + [p for p in SEED_FALLBACKS if p != password]
    last = None
    for pw in attempts:
        r = sess.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
        if r.status_code == 200:
            return r.json()["access_token"], r.json()["user"]
        last = r
    raise AssertionError(f"login failed for {email}: {last.status_code} {last.text}")


@pytest.fixture(scope="session")
def member_auth(s):
    tok, u = _login(s, "member@hyperfit.com.au", "Hyperfit#Member1")
    return {"token": tok, "user": u, "headers": {"Authorization": f"Bearer {tok}"}}


@pytest.fixture(scope="session")
def coach_auth(s):
    tok, u = _login(s, "coach@hyperfit.com.au", "Hyperfit#Coach1")
    return {"token": tok, "user": u, "headers": {"Authorization": f"Bearer {tok}"}}


@pytest.fixture(scope="session")
def admin_auth(s):
    tok, u = _login(s, "admin@hyperfit.com.au", "Hyperfit#Admin1")
    return {"token": tok, "user": u, "headers": {"Authorization": f"Bearer {tok}"}}
