"""Coach contact over WhatsApp.

This is a deep link, not an integration: members tap through to the gym's own
WhatsApp and the conversation happens there. So the only thing the server owes
the app is a number in a shape wa.me will accept.
"""
import re

import requests

TIMEOUT = 30


def _gym(api, auth):
    r = requests.get(f"{api}/member/gym", headers=auth["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()["gym"]


class TestGymWhatsApp:
    def test_number_is_served(self, api, member_auth):
        assert _gym(api, member_auth).get("whatsapp")

    def test_number_is_wa_me_safe(self, api, member_auth):
        """wa.me takes digits only - no '+', spaces or punctuation."""
        num = _gym(api, member_auth)["whatsapp"]
        assert re.fullmatch(r"\d{8,15}", num), f"{num!r} would break the wa.me link"

    def test_number_is_international(self, api, member_auth):
        """A local 04… number silently fails for anyone outside Australia."""
        assert _gym(api, member_auth)["whatsapp"].startswith("61")

    def test_display_form_is_present(self, api, member_auth):
        """Members should see a human number, not the E.164 one."""
        assert _gym(api, member_auth).get("whatsapp_display")

    def test_display_and_dial_forms_agree(self, api, member_auth):
        g = _gym(api, member_auth)
        digits = re.sub(r"\D", "", g["whatsapp_display"])
        assert digits.lstrip("0") in g["whatsapp"], "the two numbers are different people"

    def test_requires_auth(self, api):
        assert requests.get(f"{api}/member/gym", timeout=TIMEOUT).status_code == 401


class TestBusinessApiIsGone:
    """The Business API build was replaced by the deep link; its routes must not linger."""

    def test_opt_in_endpoint_removed(self, api, member_auth):
        r = requests.post(f"{api}/member/whatsapp/opt-in", json={},
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 404

    def test_webhook_removed(self, api):
        r = requests.post(f"{api}/webhook/whatsapp", json={"entry": []}, timeout=TIMEOUT)
        assert r.status_code == 404

    def test_status_endpoint_removed(self, api, member_auth):
        r = requests.get(f"{api}/member/whatsapp/status",
                         headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 404


class TestAssistantIsGone:
    """The chatbot was removed; members talk to real coaches instead."""

    def test_assistant_endpoint_removed(self, api, member_auth):
        r = requests.get(f"{api}/member/assistant",
                         headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 404

    def test_home_coach_endpoint_removed(self, api, member_auth):
        r = requests.get(f"{api}/member/home-coach",
                         headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 404

    def test_in_app_chat_is_gone_too(self, api, member_auth):
        """Coach messaging is WhatsApp now, so the in-app thread went with it.

        This asserted the opposite when only the AI assistant was removed. Leaving
        the endpoint up would accept messages into a thread no coach ever opens.
        """
        r = requests.get(f"{api}/member/chat", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 404
