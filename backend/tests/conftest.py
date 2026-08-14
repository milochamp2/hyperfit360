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


def _login(sess, email, password):
    r = sess.post(f"{API}/auth/login", json={"email": email, "password": password}, timeout=30)
    assert r.status_code == 200, f"login failed for {email}: {r.status_code} {r.text}"
    return r.json()["access_token"], r.json()["user"]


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
