"""WhatsApp Business messaging: consent, the 24-hour rule, and webhook security.

Like the Strava suite, these run whether or not the Cloud API credentials are set
on the server - "not configured" is a supported state the app explains to members,
so tests accept both outcomes where the difference is purely config.

The policy rules are tested directly against the module, since they hold
regardless of whether we can reach Meta.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import whatsapp  # noqa: E402

TIMEOUT = 30


def _status(api, auth):
    r = requests.get(f"{api}/member/whatsapp/status", headers=auth["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()


class TestStatus:
    def test_status_shape(self, api, member_auth):
        d = _status(api, member_auth)
        assert isinstance(d["configured"], bool)
        assert isinstance(d["opted_in"], bool)
        assert isinstance(d["webhook_ready"], bool)
        assert set(d["templates"]) == {
            "session_reminder", "coach_checkin", "youth_weekly_checkin", "report_ready"}

    def test_status_requires_auth(self, api):
        r = requests.get(f"{api}/member/whatsapp/status", timeout=TIMEOUT)
        assert r.status_code == 401


class TestConsent:
    """Opt-in is mandatory under Meta's policy, and must be revocable."""

    def test_opt_in_then_out(self, api, member_auth):
        h = member_auth["headers"]
        r = requests.post(f"{api}/member/whatsapp/opt-in", json={"number": "0421 327 425"},
                          headers=h, timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        assert r.json()["number"] == "61421327425", "stored in E.164 for the Cloud API"
        assert _status(api, member_auth)["opted_in"] is True

        r = requests.post(f"{api}/member/whatsapp/opt-out", headers=h, timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        assert _status(api, member_auth)["opted_in"] is False

    def test_opt_in_rejects_rubbish_numbers(self, api, member_auth):
        r = requests.post(f"{api}/member/whatsapp/opt-in", json={"number": "12"},
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 400

    def test_opt_in_requires_auth(self, api):
        r = requests.post(f"{api}/member/whatsapp/opt-in", json={}, timeout=TIMEOUT)
        assert r.status_code == 401


class TestSendingGuards:
    def test_send_requires_staff(self, api, member_auth):
        r = requests.post(f"{api}/coach/whatsapp/u_member", json={"template": "coach_checkin"},
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code in (401, 403)

    def test_send_to_unknown_member_404s(self, api, admin_auth):
        r = requests.post(f"{api}/coach/whatsapp/nope_not_a_member",
                          json={"template": "coach_checkin", "params": ["a", "b"]},
                          headers=admin_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 404

    def test_cannot_message_someone_who_never_opted_in(self, api, admin_auth, member_auth):
        """Consent is checked before we ever reach Meta."""
        requests.post(f"{api}/member/whatsapp/opt-out",
                      headers=member_auth["headers"], timeout=TIMEOUT)
        mid = member_auth["user"]["id"]
        r = requests.post(f"{api}/coach/whatsapp/{mid}",
                          json={"template": "coach_checkin", "params": ["Sam", "Coach"]},
                          headers=admin_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 409, r.text


class TestWebhookSecurity:
    def test_unsigned_webhook_is_rejected(self, api):
        r = requests.post(f"{api}/webhook/whatsapp", json={"entry": []}, timeout=TIMEOUT)
        assert r.status_code == 403, "an unsigned webhook must never be trusted"

    def test_verification_rejects_a_wrong_token(self, api):
        r = requests.get(f"{api}/webhook/whatsapp", timeout=TIMEOUT, params={
            "hub.mode": "subscribe", "hub.verify_token": "definitely-wrong",
            "hub.challenge": "12345"})
        assert r.status_code in (403, 503)


# ---- Policy rules, checked against the module itself ------------------------
class TestServiceWindow:
    """Free-form replies are only legal for 24 hours after the member writes."""

    def test_no_inbound_means_closed(self):
        assert whatsapp.in_service_window(None) is False

    def test_just_now_is_open(self):
        assert whatsapp.in_service_window(datetime.now(timezone.utc).isoformat()) is True

    def test_twenty_five_hours_is_closed(self):
        past = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()
        assert whatsapp.in_service_window(past) is False

    def test_naive_timestamp_is_treated_as_utc(self):
        naive = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
        assert whatsapp.in_service_window(naive) is True

    def test_garbage_timestamp_fails_closed(self):
        assert whatsapp.in_service_window("not-a-date") is False


class TestNumberNormalisation:
    @pytest.mark.parametrize("raw", [
        "0421 327 425", "+61 421 327 425", "(04) 2132 7425",
        "61421327425", "0061421327425",
    ])
    def test_australian_forms_all_agree(self, raw):
        assert whatsapp.normalise_msisdn(raw) == "61421327425"

    @pytest.mark.parametrize("raw", ["", "   ", "12", "abc"])
    def test_rubbish_is_refused(self, raw):
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            whatsapp.normalise_msisdn(raw)


class TestTemplates:
    def test_wrong_parameter_count_is_caught_locally(self):
        """Fail here rather than burning a paid send on a message Meta will reject."""
        import asyncio
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            asyncio.run(whatsapp.send_template("61421327425", "coach_checkin", ["only-one"]))

    def test_unknown_template_is_refused(self):
        import asyncio
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            asyncio.run(whatsapp.send_template("61421327425", "not_a_template", []))

    def test_every_template_documents_its_placeholders(self):
        for key, spec in whatsapp.TEMPLATES.items():
            assert spec["name"] == key
            assert spec["lang"] and spec["purpose"]
            assert isinstance(spec["params"], list) and spec["params"]


class TestSignature:
    def test_signature_check_fails_without_a_secret(self):
        assert whatsapp.verify_signature(b"{}", "sha256=deadbeef") is False

    def test_correct_signature_passes(self, monkeypatch):
        import hmac, hashlib
        monkeypatch.setattr(whatsapp, "APP_SECRET", "s3cret")
        body = b'{"entry":[]}'
        sig = hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
        assert whatsapp.verify_signature(body, f"sha256={sig}") is True
        assert whatsapp.verify_signature(body, "sha256=" + "0" * 64) is False


class TestWebhookParsing:
    def test_pulls_out_messages_and_statuses(self):
        payload = {"entry": [{"changes": [{"value": {
            "messages": [{"from": "61421327425", "id": "wamid.1",
                          "type": "text", "text": {"body": "hey coach"}}],
            "statuses": [{"id": "wamid.0", "status": "delivered",
                          "recipient_id": "61421327425"}],
        }}]}]}
        out = whatsapp.parse_webhook(payload)
        assert out["messages"][0]["text"] == "hey coach"
        assert out["statuses"][0]["status"] == "delivered"

    def test_empty_envelope_is_harmless(self):
        assert whatsapp.parse_webhook({}) == {"messages": [], "statuses": []}
