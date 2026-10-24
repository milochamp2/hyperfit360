"""Protections around members' data: sessions, guessing limits, share links,
and what the server tells a stranger about itself.

The first group are pure functions and always run. The rest need a server
(EXPO_PUBLIC_BACKEND_URL, defaulting to a local one).
"""
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

TIMEOUT = 30
BACKEND = Path(__file__).resolve().parents[1]


def _server():
    import server
    return server


class TestShareLinks:
    def test_a_fresh_link_works(self):
        s = _server()
        assert not s.share_link_expired({"updated_at": datetime.now(timezone.utc).isoformat()})

    def test_an_old_link_expires(self):
        s = _server()
        old = (datetime.now(timezone.utc) - timedelta(days=s.SHARE_LINK_DAYS + 1)).isoformat()
        assert s.share_link_expired({"created_at": old})

    def test_resharing_refreshes_the_clock(self):
        s = _server()
        old = (datetime.now(timezone.utc) - timedelta(days=400)).isoformat()
        assert not s.share_link_expired({"created_at": old,
                                         "updated_at": datetime.now(timezone.utc).isoformat()})

    def test_a_record_with_no_date_is_treated_as_expired(self):
        assert _server().share_link_expired({})

    def test_new_tokens_are_long_and_unguessable(self):
        s = _server()
        tokens = {s.new_share_token() for _ in range(50)}
        assert len(tokens) == 50 and all(len(t) >= 20 for t in tokens)

    def test_short_early_tokens_are_replaced_on_reshare(self):
        s = _server()
        now = datetime.now(timezone.utc).isoformat()
        assert not s._share_reusable({"token": "a1b2c3d4e5f6a7b8", "updated_at": now})
        assert s._share_reusable({"token": s.new_share_token(), "updated_at": now})
        assert not s._share_reusable(None)


class TestPublishedPasswords:
    def test_every_password_written_in_the_repo_is_refused_for_staff(self):
        """If someone adds another seed or fixture password, it must join the list."""
        s = _server()
        found = set()
        for f in list(BACKEND.glob("*.py")) + list((BACKEND / "tests").glob("*.py")):
            found |= set(re.findall(r'"(Hyperfit[^"\s]{1,20})"', f.read_text(encoding="utf-8")))
        assert found, "expected to find the seed passwords"
        assert found <= s.PUBLISHED_PASSWORDS, found - s.PUBLISHED_PASSWORDS


# ---------------------------------------------------------------------------
# Against a server
# ---------------------------------------------------------------------------

def _register(api):
    email = f"sec_{uuid.uuid4().hex[:8]}@example.com"
    password = "SecTest123#x"
    r = requests.post(f"{api}/auth/register", timeout=TIMEOUT,
                      json={"email": email, "password": password, "name": "Sec Tester"})
    assert r.status_code == 200, r.text
    return email, password, r.json()["access_token"]


def _me(api, token):
    return requests.get(f"{api}/auth/me", headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT)


def _delete(api, token, password):
    requests.delete(f"{api}/member/account", headers={"Authorization": f"Bearer {token}"},
                    json={"confirm": "DELETE", "password": password}, timeout=TIMEOUT)


class TestWhatStrangersSee:
    def test_the_api_map_is_not_published(self, api):
        base = api[: -len("/api")]
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert requests.get(base + path, timeout=TIMEOUT).status_code == 404, path

    def test_responses_carry_security_headers(self, api):
        h = requests.get(f"{api}/", timeout=TIMEOUT).headers
        assert h.get("X-Content-Type-Options") == "nosniff"
        assert h.get("X-Frame-Options") == "DENY"
        assert "max-age" in h.get("Strict-Transport-Security", "")
        assert h.get("Cache-Control") == "no-store"
        assert "frame-ancestors 'none'" in h.get("Content-Security-Policy", "")

    def test_the_build_checklist_is_staff_only(self, api, member_auth):
        assert requests.get(f"{api}/download/checklist", timeout=TIMEOUT).status_code == 401
        r = requests.get(f"{api}/download/checklist", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 403

    def test_an_unknown_share_link_reveals_nothing(self, api):
        r = requests.get(f"{api}/share/report/{uuid.uuid4().hex}", timeout=TIMEOUT)
        assert r.status_code == 404
        assert "noindex" in r.headers.get("X-Robots-Tag", "")


class TestSessionsEndWithThePassword:
    def test_changing_the_password_signs_out_everything_else(self, api):
        email, password, old_token = _register(api)
        r = requests.post(f"{api}/auth/change-password", timeout=TIMEOUT,
                          headers={"Authorization": f"Bearer {old_token}"},
                          json={"current_password": password, "new_password": "Changed123#y"})
        assert r.status_code == 200, r.text
        new_token = r.json()["access_token"]
        assert _me(api, old_token).status_code == 401, "the old session should be over"
        assert _me(api, new_token).status_code == 200, "the session that changed it carries on"
        _delete(api, new_token, "Changed123#y")

    def test_signing_in_again_after_a_change_works(self, api):
        email, password, token = _register(api)
        requests.post(f"{api}/auth/change-password", headers={"Authorization": f"Bearer {token}"},
                      json={"current_password": password, "new_password": "Again123#z"}, timeout=TIMEOUT)
        r = requests.post(f"{api}/auth/login", json={"email": email, "password": "Again123#z"}, timeout=TIMEOUT)
        assert r.status_code == 200 and _me(api, r.json()["access_token"]).status_code == 200
        _delete(api, r.json()["access_token"], "Again123#z")


class TestAccessCodesCannotBeGuessed:
    def test_ten_wrong_codes_lock_redeeming_even_for_a_right_one(self, api, admin_auth):
        email, password, token = _register(api)
        h = {"Authorization": f"Bearer {token}"}
        real = requests.post(f"{api}/admin/access-codes", headers=admin_auth["headers"], timeout=TIMEOUT,
                             json={"type": "app", "reusable": False, "label": "lockout test"}).json()
        try:
            for _ in range(10):
                r = requests.post(f"{api}/access/redeem", json={"code": "HYPER-WRONG"}, headers=h, timeout=TIMEOUT)
                assert r.status_code == 404
            r = requests.post(f"{api}/access/redeem", json={"code": real["code"]}, headers=h, timeout=TIMEOUT)
            assert r.status_code == 429, "a locked-out guesser must not learn which code is right"
        finally:
            requests.delete(f"{api}/admin/access-codes/{real['id']}", headers=admin_auth["headers"], timeout=TIMEOUT)
            _delete(api, token, password)
