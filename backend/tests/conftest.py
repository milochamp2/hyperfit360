import os
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "http://127.0.0.1:8001").rstrip("/")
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
    """Log in with the first password that works, and say which one it was.

    Returning the password matters: a test that changes an account's password
    has to put back the one this target actually uses, not a guess. Guessing
    the preview password is what silently locked people out of the local
    member account after every test run.
    """
    attempts = [password] + [p for p in SEED_FALLBACKS if p != password]
    last = None
    for pw in attempts:
        r = sess.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
        if r.status_code == 200:
            return r.json()["access_token"], r.json()["user"], pw
        last = r
    raise AssertionError(f"login failed for {email}: {last.status_code} {last.text}")


def _auth(tok, u, pw):
    return {"token": tok, "user": u, "password": pw,
            "headers": {"Authorization": f"Bearer {tok}"}}


@pytest.fixture(scope="session")
def member_auth(s):
    return _auth(*_login(s, "member@hyperfit.com.au", "Hyperfit#Member1"))


@pytest.fixture(scope="session")
def coach_auth(s):
    return _auth(*_login(s, "coach@hyperfit.com.au", "Hyperfit#Coach1"))


@pytest.fixture(scope="session")
def admin_auth(s):
    return _auth(*_login(s, "admin@hyperfit.com.au", "Hyperfit#Admin1"))
