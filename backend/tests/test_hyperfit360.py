"""
HYPERFIT360 iteration 4 tests:
- Password reset (forgot / reset flows, security branches)
- Recovery tracking (GET + POST /api/member/recovery)
- Partners directory (GET /api/member/partners)
"""
import os
import sys
from pathlib import Path
import asyncio
import pytest

# Backend modules, for the content the API is supposed to be serving.
# (This pointed at /app/backend, a path from the old hosting.)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from content import PARTNERS  # noqa: E402


# ----- Password reset --------------------------------------------------

class TestForgotPassword:
    def test_forgot_password_known_email_generic_success(self, s, api):
        r = s.post(f"{api}/auth/forgot-password", json={"email": "member@hyperfit.com.au"}, timeout=30)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body.get("ok") is True
        assert "reset code has been sent" in body.get("message", "").lower()

    def test_forgot_password_unknown_email_same_generic_success(self, s, api):
        r = s.post(f"{api}/auth/forgot-password", json={"email": "nobody-xyz-does-not-exist@example.com"}, timeout=30)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body.get("ok") is True
        # No enumeration: same message shape as the known-email case
        assert "reset code has been sent" in body.get("message", "").lower()

    def test_forgot_password_invalid_email_format(self, s, api):
        r = s.post(f"{api}/auth/forgot-password", json={"email": "not-an-email"}, timeout=30)
        assert r.status_code == 422

    def test_forgot_password_creates_password_reset_doc(self, s, api):
        # Fire request and assert db.password_resets contains a doc for the known email
        r = s.post(f"{api}/auth/forgot-password", json={"email": "member@hyperfit.com.au"}, timeout=30)
        assert r.status_code == 200
        from db import db  # type: ignore
        rec = asyncio.get_event_loop().run_until_complete(
            db.password_resets.find_one({"email": "member@hyperfit.com.au"})
        )
        assert rec is not None
        assert "code_hash" in rec
        assert "expires_at" in rec
        assert rec.get("attempts", 0) == 0


class TestResetPassword:
    def test_reset_password_no_request_returns_400(self, s, api):
        # Clear any existing record first for an unused email
        from db import db  # type: ignore
        asyncio.get_event_loop().run_until_complete(
            db.password_resets.delete_one({"email": "unused-reset@example.com"})
        )
        r = s.post(f"{api}/auth/reset-password",
                   json={"email": "unused-reset@example.com", "code": "123456", "new_password": "newpass123"}, timeout=30)
        assert r.status_code == 400
        assert "no reset request" in r.json().get("detail", "").lower()

    def test_reset_password_wrong_code_increments_attempts(self, s, api):
        # Ensure a reset request exists for the member
        s.post(f"{api}/auth/forgot-password", json={"email": "member@hyperfit.com.au"}, timeout=30)
        from db import db  # type: ignore
        # Wrong code attempt 1
        r1 = s.post(f"{api}/auth/reset-password",
                    json={"email": "member@hyperfit.com.au", "code": "000000", "new_password": "wontwork123"}, timeout=30)
        assert r1.status_code == 400
        assert "incorrect code" in r1.json().get("detail", "").lower()
        rec = asyncio.get_event_loop().run_until_complete(
            db.password_resets.find_one({"email": "member@hyperfit.com.au"})
        )
        assert rec is not None
        assert rec.get("attempts", 0) >= 1

    def test_reset_password_five_attempts_returns_429(self, s, api):
        # Seed a fresh reset record with attempts already at 5
        from db import db  # type: ignore
        from security import hash_password  # type: ignore
        from datetime import datetime, timezone, timedelta
        expires = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        asyncio.get_event_loop().run_until_complete(
            db.password_resets.replace_one(
                {"email": "member@hyperfit.com.au"},
                {"email": "member@hyperfit.com.au", "code_hash": hash_password("999999"),
                 "expires_at": expires, "attempts": 5, "created_at": expires},
                upsert=True,
            )
        )
        r = s.post(f"{api}/auth/reset-password",
                   json={"email": "member@hyperfit.com.au", "code": "000000", "new_password": "newpass123"}, timeout=30)
        assert r.status_code == 429
        assert "too many attempts" in r.json().get("detail", "").lower()

    def test_reset_password_expired_returns_400(self, s, api):
        from db import db  # type: ignore
        from security import hash_password  # type: ignore
        from datetime import datetime, timezone, timedelta
        expired = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        asyncio.get_event_loop().run_until_complete(
            db.password_resets.replace_one(
                {"email": "member@hyperfit.com.au"},
                {"email": "member@hyperfit.com.au", "code_hash": hash_password("111111"),
                 "expires_at": expired, "attempts": 0, "created_at": expired},
                upsert=True,
            )
        )
        r = s.post(f"{api}/auth/reset-password",
                   json={"email": "member@hyperfit.com.au", "code": "111111", "new_password": "newpass123"}, timeout=30)
        assert r.status_code == 400
        assert "expired" in r.json().get("detail", "").lower()

    def test_reset_password_happy_path(self, s, api):
        """Seed a known bcrypt code_hash, reset the password, and sign in with it.

        Uses a throwaway account. A reset now ends every session the account had
        - which is its purpose - so resetting the shared member@ login signed
        out every later test that relied on it.
        """
        import uuid
        from db import db  # type: ignore
        from security import hash_password  # type: ignore
        from datetime import datetime, timezone, timedelta

        email = f"reset_{uuid.uuid4().hex[:8]}@example.com"
        reg = s.post(f"{api}/auth/register", timeout=30,
                     json={"email": email, "password": "BeforeReset#1", "name": "Reset Test"})
        assert reg.status_code == 200, reg.text
        old_token = reg.json()["access_token"]

        known_code = "246810"
        expires = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        asyncio.get_event_loop().run_until_complete(
            db.password_resets.replace_one(
                {"email": email},
                {"email": email, "code_hash": hash_password(known_code),
                 "expires_at": expires, "attempts": 0, "created_at": expires},
                upsert=True,
            )
        )

        new_pw = "TempReset#Pw1"
        r = s.post(f"{api}/auth/reset-password",
                   json={"email": email, "code": known_code, "new_password": new_pw}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json().get("ok") is True

        r2 = s.post(f"{api}/auth/login", json={"email": email, "password": new_pw}, timeout=30)
        assert r2.status_code == 200, r2.text

        # Whoever held the account before the reset is signed out.
        me = s.get(f"{api}/auth/me", headers={"Authorization": f"Bearer {old_token}"}, timeout=30)
        assert me.status_code == 401

        s.delete(f"{api}/member/account", timeout=30,
                 headers={"Authorization": f"Bearer {r2.json()['access_token']}"},
                 json={"confirm": "DELETE", "password": new_pw})


# ----- Recovery --------------------------------------------------------

# ----- Partners --------------------------------------------------------

class TestPartners:
    def test_partners_match_the_directory(self, s, api, member_auth):
        """The partner list is club content, so the API must serve exactly what
        content.py holds - no more, no fewer, same ids."""
        r = s.get(f"{api}/member/partners", headers=member_auth["headers"], timeout=30)
        assert r.status_code == 200, r.text
        body = r.json()
        assert {p["id"] for p in body["partners"]} == {p["id"] for p in PARTNERS}
        # Each partner must have essential display fields
        for p in body["partners"]:
            for k in ("name", "category", "blurb", "accent", "action", "link"):
                assert k in p, f"partner {p.get('id')} missing {k}"
