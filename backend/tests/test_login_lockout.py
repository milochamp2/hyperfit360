"""Brute-force protection on sign-in.

Without a lockout a password is only as strong as an attacker's patience, since
the API answers as fast as they can ask. These tests use a throwaway account so
they never lock out a real one.
"""
import uuid

import requests

TIMEOUT = 30
MAX_ATTEMPTS = 8


def _register(api):
    email = f"locktest_{uuid.uuid4().hex[:8]}@example.com"
    password = "Lockout1234#"
    r = requests.post(f"{api}/auth/register", timeout=TIMEOUT, json={
        "email": email, "mobile": "0400000124", "password": password, "name": "Lock Tester"})
    assert r.status_code == 200, r.text
    return email, password


def _login(api, email, password):
    return requests.post(f"{api}/auth/login", timeout=TIMEOUT,
                         json={"email": email, "password": password})


class TestLockout:
    def test_wrong_password_eventually_locks_out(self, api):
        email, password = _register(api)
        for i in range(MAX_ATTEMPTS):
            assert _login(api, email, "WrongPassword1#").status_code == 401, f"attempt {i+1}"
        r = _login(api, email, "WrongPassword1#")
        assert r.status_code == 429, "the account should be locked by now"
        assert "minute" in r.text.lower()

    def test_lockout_blocks_even_the_correct_password(self, api):
        """Otherwise an attacker who guesses right on the last try still wins."""
        email, password = _register(api)
        for _ in range(MAX_ATTEMPTS):
            _login(api, email, "WrongPassword1#")
        assert _login(api, email, password).status_code == 429

    def test_a_success_clears_the_counter(self, api):
        email, password = _register(api)
        for _ in range(MAX_ATTEMPTS - 1):
            assert _login(api, email, "WrongPassword1#").status_code == 401
        assert _login(api, email, password).status_code == 200, "should still be allowed in"
        # counter reset, so a fresh run of failures is needed to lock again
        for i in range(MAX_ATTEMPTS - 1):
            assert _login(api, email, "WrongPassword1#").status_code == 401, f"attempt {i+1}"

    def test_unknown_addresses_are_counted_too(self, api):
        """Counting only known accounts would leak which emails are registered."""
        ghost = f"nobody_{uuid.uuid4().hex[:8]}@example.com"
        for _ in range(MAX_ATTEMPTS):
            assert _login(api, ghost, "whatever").status_code == 401
        assert _login(api, ghost, "whatever").status_code == 429

    def test_one_account_lockout_does_not_affect_another(self, api):
        a_email, _ = _register(api)
        b_email, b_password = _register(api)
        for _ in range(MAX_ATTEMPTS):
            _login(api, a_email, "WrongPassword1#")
        assert _login(api, a_email, "WrongPassword1#").status_code == 429
        assert _login(api, b_email, b_password).status_code == 200, \
            "locking one account must not lock everyone"
