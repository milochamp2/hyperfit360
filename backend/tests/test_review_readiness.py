"""The things App Review checks that are easy to break without noticing.

Each test names the guideline it protects. Most are about what a reviewer can
reach: a button that only errors, a permission prompt for something the app
never does, or a new account with no way to delete it all get apps rejected.
"""
import asyncio
import json
import sys
import uuid
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
import apple_auth  # noqa: E402

TIMEOUT = 30
FRONTEND = ROOT / "frontend"
APP = json.loads((FRONTEND / "app.json").read_text(encoding="utf-8"))["expo"]
QA = ("qa_member@hyperfit.com.au", "Qa1234#pass")


def _plugin(name):
    for p in APP["plugins"]:
        if isinstance(p, list) and p[0] == name:
            return p[1]
    return None


# ----------------------------------------------------------------------------
# Build settings
# ----------------------------------------------------------------------------

class TestBuildSettings:
    def test_iphone_only(self):
        """supportsTablet makes iPad screenshots mandatory and invites iPad layout rejections (2.4.1)."""
        assert APP["ios"]["supportsTablet"] is False

    def test_export_compliance_is_answered_in_the_build(self):
        """HTTPS only, so exempt; declaring it skips the question on every upload."""
        assert APP["ios"]["infoPlist"]["ITSAppUsesNonExemptEncryption"] is False

    def test_no_microphone_permission_for_an_app_that_never_records(self):
        """5.1.1: every permission string must match a real use. Both camera plugins add one by default."""
        assert "NSMicrophoneUsageDescription" not in APP["ios"]["infoPlist"]
        assert _plugin("expo-camera")["microphonePermission"] is False
        assert _plugin("expo-camera")["recordAudioAndroid"] is False
        assert _plugin("expo-image-picker")["microphonePermission"] is False

    def test_camera_prompt_says_what_the_camera_is_for(self):
        """5.1.1(i): a vague purpose string is a common rejection."""
        for text in (APP["ios"]["infoPlist"]["NSCameraUsageDescription"], _plugin("expo-camera")["cameraPermission"]):
            assert "QR" in text and "access code" in text

    def test_google_plugin_is_added_only_with_a_client_id(self):
        """The plugin fails the build without an iOS client id, so app.config.js adds it conditionally."""
        assert "@react-native-google-signin/google-signin" not in [
            p if isinstance(p, str) else p[0] for p in APP["plugins"]]
        assert "iosUrlScheme" in (FRONTEND / "app.config.js").read_text(encoding="utf-8")


class TestScreens:
    """Static checks on screens a reviewer is certain to see."""

    def test_google_button_is_hidden_until_google_is_configured(self):
        """2.1: a sign-in button that can only fail."""
        login = (FRONTEND / "app" / "login.tsx").read_text(encoding="utf-8")
        assert "GOOGLE_AVAILABLE ? (" in login

    def test_a_member_without_a_code_can_still_delete_their_account(self):
        """5.1.1(v): anyone who signs up and has no gym code never leaves the unlock screen."""
        unlock = (FRONTEND / "app" / "unlock.tsx").read_text(encoding="utf-8")
        assert "<DeleteAccountForm" in unlock

    def test_enter_sends_a_message(self):
        """A multiline box swallows Enter, so both composers wire it up
        explicitly. Without this the community feed looked read-only on a
        computer: typing and pressing Enter did nothing at all."""
        src = (FRONTEND / "app/(member)/whatsapp.tsx").read_text(encoding="utf-8")
        assert "enterToSend(send)" in src, "coach chat does not send on Enter"

    def test_policies_open_from_any_state(self):
        """The auth gate used to bounce the unlock and onboarding screens' policy links straight back."""
        layout = (FRONTEND / "app" / "_layout.tsx").read_text(encoding="utf-8")
        assert 'if (root === "legal") return;' in layout


# ----------------------------------------------------------------------------
# User-generated content (1.2)
# ----------------------------------------------------------------------------

@pytest.fixture(scope="module")
def qa(api):
    r = requests.post(f"{api}/auth/login", json={"email": QA[0], "password": QA[1]}, timeout=TIMEOUT)
    if r.status_code != 200:
        pytest.skip("no QA account on this backend")
    return {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}, "user": r.json()["user"]}


class TestNoMemberToMemberContent:
    """The community feed was removed, so guideline 1.2 no longer applies: there
    is nothing members publish to each other to report, block or filter. These
    keep it that way, because bringing the feed back quietly would bring the
    obligations back with it."""

    @pytest.mark.parametrize("path", ["/community/messages", "/community/unread",
                                      "/community/members", "/member/blocks", "/coach/reports"])
    def test_feed_endpoints_are_gone(self, api, qa, path):
        assert requests.get(f"{api}{path}", headers=qa["headers"], timeout=TIMEOUT).status_code == 404

    def test_posting_is_gone(self, api, qa):
        r = requests.post(f"{api}/community/messages", headers=qa["headers"], timeout=TIMEOUT,
                          json={"text": "hello"})
        assert r.status_code == 404

    def test_the_message_room_is_gone(self):
        for gone in ("src/CommunityRoom.tsx", "app/community.tsx", "app/(coach)/moderation.tsx"):
            assert not (FRONTEND / gone).exists(), f"{gone} is back"

    def test_the_community_page_is_read_only(self):
        """Members read what coaches post there; they do not write to it."""
        page = (FRONTEND / "app/(member)/community.tsx").read_text(encoding="utf-8")
        assert "TextInput" not in page, "the community page has a text box again"
        assert "api.post" not in page, "the community page can write again"

    def test_events_still_reach_members(self, api, qa):
        """What replaced the feed: coaches post, members read."""
        r = requests.get(f"{api}/community/events", headers=qa["headers"], timeout=TIMEOUT)
        assert r.status_code == 200
        assert isinstance(r.json()["events"], list)

    def test_members_cannot_post_events(self, api, qa):
        r = requests.post(f"{api}/community/events", headers=qa["headers"], timeout=TIMEOUT,
                          json={"title": "Member event"})
        assert r.status_code == 403


# ----------------------------------------------------------------------------
# Accounts
# ----------------------------------------------------------------------------

class TestSignUp:
    def test_mobile_number_is_optional(self, api):
        """5.1.1(ii): do not require personal details the service can run without."""
        email = f"nomobile_{uuid.uuid4().hex[:8]}@example.com"
        r = requests.post(f"{api}/auth/register", timeout=TIMEOUT,
                          json={"email": email, "password": "NoMobile123#", "name": "No Mobile"})
        assert r.status_code == 200, r.text
        user, headers = r.json()["user"], {"Authorization": f"Bearer {r.json()['access_token']}"}
        assert user["has_password"] is True
        # tidy up: this account exists only for the test
        d = requests.delete(f"{api}/member/account", headers=headers, timeout=TIMEOUT,
                            json={"confirm": "DELETE", "password": "NoMobile123#"})
        assert d.status_code == 200

    def test_signing_up_never_grants_staff_rights(self, api):
        """seed.py creates the club admin directly, so the "first account claims
        admin" bootstrap saw an unclaimed flag on a seeded database and handed
        admin to whoever signed up next. It did exactly that to the App Store
        review account on production."""
        email = f"role_{uuid.uuid4().hex[:8]}@example.com"
        r = requests.post(f"{api}/auth/register", timeout=TIMEOUT,
                          json={"email": email, "password": "RoleCheck123#", "name": "Role Check"})
        assert r.status_code == 200, r.text
        user, headers = r.json()["user"], {"Authorization": f"Bearer {r.json()['access_token']}"}
        assert user["role"] == "member", f"a new sign-up came back as {user['role']}"
        assert user["app_unlocked"] is False, "a new sign-up skipped the access code"
        assert requests.get(f"{api}/coach/members", headers=headers, timeout=TIMEOUT).status_code == 403
        assert requests.get(f"{api}/admin/users", headers=headers, timeout=TIMEOUT).status_code == 403
        requests.delete(f"{api}/member/account", headers=headers, timeout=TIMEOUT,
                        json={"confirm": "DELETE", "password": "RoleCheck123#"})

    def test_the_app_is_told_whether_to_ask_for_a_password(self, api, qa):
        me = requests.get(f"{api}/auth/me", headers=qa["headers"], timeout=TIMEOUT).json()
        assert me["has_password"] is True
        assert "hashed_password" not in me and "apple_refresh_token" not in me


class TestAppleRevocation:
    """Apple requires revoking Sign in with Apple tokens when an account is deleted."""

    def test_client_secret_is_signed_the_way_apple_expects(self, monkeypatch):
        import jwt
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        key = ec.generate_private_key(ec.SECP256R1())
        pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption()).decode()
        monkeypatch.setenv("APPLE_TEAM_ID", "TEAM123456")
        monkeypatch.setenv("APPLE_KEY_ID", "KEY1234567")
        monkeypatch.setenv("APPLE_PRIVATE_KEY", pem.replace("\n", "\\n"))   # one-line env form

        token = apple_auth._client_secret()
        assert jwt.get_unverified_header(token)["kid"] == "KEY1234567"
        claims = jwt.decode(token, key.public_key(), algorithms=["ES256"], audience="https://appleid.apple.com")
        assert claims["iss"] == "TEAM123456" and claims["sub"] == apple_auth.CLIENT_ID
        assert claims["exp"] - claims["iat"] <= 15777000          # Apple's six-month ceiling

    def test_without_keys_sign_in_is_untouched(self, monkeypatch):
        monkeypatch.delenv("APPLE_TEAM_ID", raising=False)
        assert asyncio.run(apple_auth.refresh_token_for("any-code")) is None
        assert asyncio.run(apple_auth.revoke("any-token")) is False

    def test_deletion_revokes(self):
        server = (ROOT / "backend" / "server.py").read_text(encoding="utf-8")
        assert 'await apple_auth.revoke(u["apple_refresh_token"])' in server


class TestPolicies:
    def test_privacy_policy_names_whatsapp(self, api):
        """5.1.2: every third party that receives personal data has to be disclosed."""
        doc = json.dumps(requests.get(f"{api}/legal/privacy", timeout=TIMEOUT).json())
        assert "WhatsApp" in doc and "Meta" in doc

    def test_coach_messages_are_deleted_with_the_account(self):
        server = (ROOT / "backend" / "server.py").read_text(encoding="utf-8")
        start = server.index("MEMBER_DATA_COLLECTIONS = [")
        assert '"coach_messages"' in server[start:server.index("]", start)]
