"""
HYPERFIT360 iteration 4 tests:
- Password reset (forgot / reset flows, security branches)
- Recovery tracking (GET + POST /api/member/recovery)
- Partners directory (GET /api/member/partners)
"""
import os
import sys
import asyncio
import pytest

# Allow importing backend modules for direct db manipulation to seed a known code
sys.path.insert(0, "/app/backend")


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

    def test_reset_password_happy_path_then_restore(self, s, api, member_auth):
        """Seed a known bcrypt code_hash, reset password, then restore original password.

        The restore uses the password member_auth actually logged in with. It used
        to hard-code the preview server's password, so on a local database every
        run left member@ with a password nobody signing in by hand knew.
        """
        original_pw = member_auth["password"]
        from db import db  # type: ignore
        from security import hash_password  # type: ignore
        from datetime import datetime, timezone, timedelta

        known_code = "246810"
        expires = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        asyncio.get_event_loop().run_until_complete(
            db.password_resets.replace_one(
                {"email": "member@hyperfit.com.au"},
                {"email": "member@hyperfit.com.au", "code_hash": hash_password(known_code),
                 "expires_at": expires, "attempts": 0, "created_at": expires},
                upsert=True,
            )
        )

        new_pw = "TempReset#Pw1"
        r = s.post(f"{api}/auth/reset-password",
                   json={"email": "member@hyperfit.com.au", "code": known_code, "new_password": new_pw}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json().get("ok") is True

        # Verify login works with new password
        r2 = s.post(f"{api}/auth/login",
                    json={"email": "member@hyperfit.com.au", "password": new_pw}, timeout=30)
        assert r2.status_code == 200, r2.text

        # RESTORE original password via the same flow so downstream tests keep working
        asyncio.get_event_loop().run_until_complete(
            db.password_resets.replace_one(
                {"email": "member@hyperfit.com.au"},
                {"email": "member@hyperfit.com.au", "code_hash": hash_password(known_code),
                 "expires_at": expires, "attempts": 0, "created_at": expires},
                upsert=True,
            )
        )
        r3 = s.post(f"{api}/auth/reset-password",
                    json={"email": "member@hyperfit.com.au", "code": known_code,
                          "new_password": original_pw}, timeout=30)
        assert r3.status_code == 200, r3.text

        # Confirm original password login is restored
        r4 = s.post(f"{api}/auth/login",
                    json={"email": "member@hyperfit.com.au", "password": original_pw}, timeout=30)
        assert r4.status_code == 200, "Failed to restore original member password"


# ----- Recovery --------------------------------------------------------

class TestRecovery:
    def test_get_recovery_returns_4_modalities(self, s, api, member_auth):
        r = s.get(f"{api}/member/recovery", headers=member_auth["headers"], timeout=30)
        assert r.status_code == 200, r.text
        body = r.json()
        keys = [m["key"] for m in body["modalities"]]
        assert set(keys) == {"cold_bath", "hot_bath", "sauna", "recovery_boots"}
        # week_totals and totals shape
        assert isinstance(body.get("week_total"), int)
        assert isinstance(body.get("week_totals"), dict)
        for k in ("cold_bath", "hot_bath", "sauna", "recovery_boots"):
            assert k in body["week_totals"]
        assert isinstance(body.get("streak"), int)
        assert isinstance(body.get("recent"), list)

    def test_post_recovery_log_and_reflect(self, s, api, member_auth):
        payload = {"entries": {"cold_bath": 9, "hot_bath": 9, "sauna": 15, "recovery_boots": 20}}
        r = s.post(f"{api}/member/recovery/log", headers=member_auth["headers"], json=payload, timeout=30)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body.get("ok") is True
        assert body.get("total") == 53

        # GET reflects today's minutes and streak >= 1
        r2 = s.get(f"{api}/member/recovery", headers=member_auth["headers"], timeout=30)
        assert r2.status_code == 200
        d = r2.json()
        assert d.get("today_total") == 53
        assert d.get("streak", 0) >= 1
        # per-modality minutes present in modalities list
        mmap = {m["key"]: m["minutes"] for m in d["modalities"]}
        assert mmap["cold_bath"] == 9
        assert mmap["sauna"] == 15
        assert mmap["recovery_boots"] == 20

    def test_recovery_requires_auth(self, s, api):
        r = s.get(f"{api}/member/recovery", timeout=30)
        assert r.status_code in (401, 403)


# ----- Partners --------------------------------------------------------

class TestPartners:
    def test_get_partners_returns_three(self, s, api, member_auth):
        r = s.get(f"{api}/member/partners", headers=member_auth["headers"], timeout=30)
        assert r.status_code == 200, r.text
        body = r.json()
        assert "partners" in body
        assert len(body["partners"]) == 3
        ids = {p["id"] for p in body["partners"]}
        assert ids == {"osteo", "nutrition_warehouse", "health_fitness"}
        # Each partner must have essential display fields
        for p in body["partners"]:
            for k in ("name", "category", "blurb", "icon", "accent", "action"):
                assert k in p, f"partner {p.get('id')} missing {k}"
