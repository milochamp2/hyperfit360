"""The owner's view of which integrations are switched on.

Every integration here is a set of environment variables on the host, so short
of triggering the feature there has been no way to tell whether a key actually
landed - and for Apple token revocation, triggering it means deleting a real
account. This page answers the question without that.

It must never hand back a value: it is read by the owner, but a leaked
Cloudinary secret or Apple key is a leaked secret whoever reads it.
"""
import requests

TIMEOUT = 30

SECRET_VARS = ("APPLE_PRIVATE_KEY", "APPLE_KEY_ID", "WHATSAPP_ACCESS_TOKEN",
               "WHATSAPP_APP_SECRET", "CLOUDINARY_API_SECRET", "SMTP_PASSWORD",
               "ANTHROPIC_API_KEY", "OPENAI_API_KEY")


def _status(api, auth):
    r = requests.get(f"{api}/admin/integrations", headers=auth["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()


class TestWhoCanRead:
    def test_a_stranger_cannot(self, api):
        r = requests.get(f"{api}/admin/integrations", timeout=TIMEOUT)
        assert r.status_code == 401

    def test_a_member_cannot(self, api, member_auth):
        r = requests.get(f"{api}/admin/integrations", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 403

    def test_a_coach_cannot(self, api, coach_auth):
        r = requests.get(f"{api}/admin/integrations", headers=coach_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 403


class TestWhatItSays:
    def test_every_integration_is_listed(self, api, admin_auth):
        d = _status(api, admin_auth)
        keys = {i["key"] for i in d["integrations"]}
        assert {"apple_signin", "apple_revocation", "google_signin",
                "email", "coach_chat", "photos"} <= keys
        assert d["total"] == len(d["integrations"])
        assert 0 <= d["ready_count"] <= d["total"]

    def test_each_row_says_what_is_missing_and_why_it_matters(self, api, admin_auth):
        for i in _status(api, admin_auth)["integrations"]:
            assert isinstance(i["ready"], bool), i["key"]
            assert isinstance(i["missing"], list), i["key"]
            assert i["note"], f"{i['key']} does not say what turning it off costs"
            # A row that is ready has nothing outstanding, and vice versa.
            if i["ready"]:
                assert i["missing"] == [], i["key"]

    def test_apple_revocation_names_the_three_variables(self, api, admin_auth):
        """Naming them is the whole point: the owner has to know what to paste."""
        row = next(i for i in _status(api, admin_auth)["integrations"]
                   if i["key"] == "apple_revocation")
        if not row["ready"]:
            assert set(row["missing"]) <= {"APPLE_TEAM_ID", "APPLE_KEY_ID", "APPLE_PRIVATE_KEY"}
            assert row["missing"], "an unready row has to say what is outstanding"


class TestEveryCredentialIsListed:
    """A key this page does not mention is a key nobody knows is missing.

    ANTHROPIC_API_KEY was exactly that: unset on the host, with three staff
    features quietly answering 503 because the one screen that would have said
    so did not look at it.
    """

    def test_the_ai_key_is_reported(self, api, admin_auth):
        """Either provider's key switches the feature on, so an unready row
        names both rather than sending someone to the wrong console."""
        row = next((i for i in _status(api, admin_auth)["integrations"] if i["key"] == "ai"), None)
        assert row, "no AI provider is listed on the integrations page"
        if not row["ready"]:
            assert set(row["missing"]) == {"OPENAI_API_KEY", "ANTHROPIC_API_KEY"}
        else:
            # A ready row names what is actually running, so the bill and the
            # screen agree.
            assert row["missing"] == []
            assert any(p in row["name"].lower() for p in ("openai", "anthropic")), row["name"]

    def test_it_says_no_member_feature_depends_on_it(self, api, admin_auth):
        """Whether a member touches AI is the question App Review asked."""
        row = next(i for i in _status(api, admin_auth)["integrations"] if i["key"] == "ai")
        assert "member" in row["note"].lower()


class TestItLeaksNothing:
    def test_no_secret_value_appears_anywhere_in_the_response(self, api, admin_auth):
        """Variable NAMES are the help; values are somebody's credentials."""
        import os
        raw = requests.get(f"{api}/admin/integrations", headers=admin_auth["headers"],
                           timeout=TIMEOUT).text
        for var in SECRET_VARS:
            value = (os.environ.get(var) or "").strip()
            if len(value) >= 8:
                assert value not in raw, f"{var}'s value came back in the response"
