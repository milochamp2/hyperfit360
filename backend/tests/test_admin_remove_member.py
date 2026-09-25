"""An admin removing a member's account.

Only the member themselves could delete an account before, which left the club
stuck whenever someone forgot their password or left without tidying up. The
guards matter more than the happy path: this erases training history, and the
one account that must never go this way is a staff account.

Every test works on throwaway accounts it creates itself.
"""
import uuid

import requests

TIMEOUT = 30


def _member(api, name="TEST Removable"):
    email = f"remove_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{api}/auth/register", timeout=TIMEOUT,
                      json={"email": email, "password": "Removable123#", "name": name})
    assert r.status_code == 200, r.text
    j = r.json()
    return {"id": j["user"]["id"], "email": email, "password": "Removable123#",
            "headers": {"Authorization": f"Bearer {j['access_token']}"}}


def _remove(api, auth, member_id, confirm="REMOVE"):
    return requests.delete(f"{api}/admin/members/{member_id}", headers=auth["headers"],
                           json={"confirm": confirm}, timeout=TIMEOUT)


class TestGuards:
    def test_requires_auth(self, api):
        assert requests.delete(f"{api}/admin/members/u_whoever", json={"confirm": "REMOVE"},
                               timeout=TIMEOUT).status_code == 401

    def test_a_member_cannot_remove_anyone(self, api, member_auth):
        m = _member(api)
        assert _remove(api, member_auth, m["id"]).status_code == 403
        assert requests.get(f"{api}/auth/me", headers=m["headers"], timeout=TIMEOUT).status_code == 200

    def test_a_coach_cannot_remove_anyone(self, api, coach_auth):
        """Coaches see member records; erasing one is the owner's call."""
        m = _member(api)
        assert _remove(api, coach_auth, m["id"]).status_code == 403
        assert requests.get(f"{api}/auth/me", headers=m["headers"], timeout=TIMEOUT).status_code == 200

    def test_the_confirmation_word_is_required(self, api, admin_auth):
        m = _member(api)
        assert _remove(api, admin_auth, m["id"], confirm="remove").status_code == 400
        assert requests.get(f"{api}/auth/me", headers=m["headers"], timeout=TIMEOUT).status_code == 200
        _remove(api, admin_auth, m["id"])          # tidy up

    def test_staff_accounts_are_not_removable(self, api, admin_auth, coach_auth):
        """A mis-tap here would delete the account that runs the club."""
        r = _remove(api, admin_auth, coach_auth["user"]["id"])
        assert r.status_code == 403, r.text
        assert requests.get(f"{api}/auth/me", headers=coach_auth["headers"], timeout=TIMEOUT).status_code == 200

    def test_an_admin_cannot_remove_themselves(self, api, admin_auth):
        r = _remove(api, admin_auth, admin_auth["user"]["id"])
        assert r.status_code in (400, 403)
        assert requests.get(f"{api}/auth/me", headers=admin_auth["headers"], timeout=TIMEOUT).status_code == 200

    def test_unknown_member_is_a_404(self, api, admin_auth):
        assert _remove(api, admin_auth, "u_does_not_exist").status_code == 404


class TestRemoval:
    def test_the_account_and_its_training_go(self, api, admin_auth):
        m = _member(api)
        logged = requests.post(f"{api}/member/workout-log", headers=m["headers"], timeout=TIMEOUT, json={
            "session_id": "sess_lower", "session_title": "Lower Body", "week": 1, "day": "tuesday",
            "entries": [{"exercise_id": "ex_p3_squat", "exercise_name": "Back Squat",
                         "sets": [{"load": 60, "reps": 5, "rpe": 7}], "completed": True}]})
        assert logged.status_code == 200, logged.text

        r = _remove(api, admin_auth, m["id"])
        assert r.status_code == 200, r.text
        assert r.json()["removed"]["email"] == m["email"]
        assert r.json()["deleted"].get("workout_logs"), "the training history stayed behind"

        # The token dies with the account, and the email is free again.
        assert requests.get(f"{api}/auth/me", headers=m["headers"], timeout=TIMEOUT).status_code == 401
        again = requests.post(f"{api}/auth/register", timeout=TIMEOUT,
                              json={"email": m["email"], "password": "Removable123#", "name": "Back Again"})
        assert again.status_code == 200, "the email should be free to sign up with again"
        _remove(api, admin_auth, again.json()["user"]["id"])

    def test_removal_is_written_to_the_audit_trail(self, api, admin_auth):
        """Deleting someone's records is exactly what an audit log is for."""
        m = _member(api, name="TEST Audited")
        _remove(api, admin_auth, m["id"])
        events = requests.get(f"{api}/admin/audit", headers=admin_auth["headers"], timeout=TIMEOUT).json()
        assert any(e.get("action") == "member_removed" and e.get("record") == m["id"] for e in events), \
            "no member_removed entry for this removal"
