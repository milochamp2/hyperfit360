"""Sign in with Apple - App Store guideline 4.8.

The whole security of this flow rests on one property: a token is only believed
after its signature is checked against Apple's published keys. So the tests that
matter are the rejections. A forged token must never produce a session, however
well-formed its claims look.
"""
import sys
import time
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import apple_auth  # noqa: E402

TIMEOUT = 30


class TestEndpointRejections:
    def test_missing_token_is_refused(self, api):
        r = requests.post(f"{api}/auth/apple", json={}, timeout=TIMEOUT)
        assert r.status_code == 422

    def test_empty_token_is_refused(self, api):
        r = requests.post(f"{api}/auth/apple", json={"identity_token": ""}, timeout=TIMEOUT)
        assert r.status_code in (400, 401)

    def test_garbage_token_is_refused(self, api):
        r = requests.post(f"{api}/auth/apple", json={"identity_token": "not-a-jwt"}, timeout=TIMEOUT)
        assert r.status_code == 401

    def test_self_signed_token_is_refused(self, api):
        """The attack this endpoint exists to survive: a token we forged ourselves.

        Claims are perfectly shaped; the only thing wrong is that Apple did not
        sign it. Anything other than a 401 means signatures are not being checked.
        """
        import jwt as pyjwt
        forged = pyjwt.encode(
            {
                "iss": "https://appleid.apple.com",
                "aud": "au.com.hyperfit.app",
                "sub": "000123.forged.attacker",
                "email": "attacker@example.com",
                "email_verified": "true",
                "iat": int(time.time()),
                "exp": int(time.time()) + 3600,
            },
            "a-secret-apple-does-not-have",
            algorithm="HS256",
        )
        r = requests.post(f"{api}/auth/apple", json={"identity_token": forged}, timeout=TIMEOUT)
        assert r.status_code == 401, "a self-signed token must never create a session"
        assert "access_token" not in r.text

    def test_no_account_is_created_by_a_rejected_token(self, api):
        """A refused sign-in must leave no trace behind it."""
        r = requests.post(f"{api}/auth/apple",
                          json={"identity_token": "still-not-a-jwt"}, timeout=TIMEOUT)
        assert r.status_code == 401
        assert "user" not in r.json()


class TestVerifier:
    """Checked directly, since these hold with or without a running server."""

    def test_empty_token_raises(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            apple_auth.verify_identity_token("")

    def test_garbage_raises(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            apple_auth.verify_identity_token("aaa.bbb.ccc")

    def test_audience_is_the_bundle_id(self):
        """A mismatch here is the classic cause of every sign-in failing at once."""
        assert apple_auth.CLIENT_ID == "au.com.hyperfit.app"

    def test_issuer_is_apple(self):
        assert apple_auth.APPLE_ISSUER == "https://appleid.apple.com"
        assert apple_auth.APPLE_KEYS_URL.startswith("https://appleid.apple.com")


class TestDisplayName:
    def test_builds_a_full_name(self):
        assert apple_auth.display_name({"givenName": "Sam", "familyName": "Tan"}) == "Sam Tan"

    def test_handles_a_partial_name(self):
        assert apple_auth.display_name({"givenName": "Sam", "familyName": None}) == "Sam"

    def test_withheld_name_is_none(self):
        """Apple lets people hide their name; the caller falls back to the email."""
        assert apple_auth.display_name(None) is None
        assert apple_auth.display_name({"givenName": "", "familyName": ""}) is None
