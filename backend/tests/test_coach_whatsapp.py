"""The coach's WhatsApp number: valid for the relay, and never shown to members.

Members chat with coaches in the app (relay tested in test_coach_chat.py). The
number is a coach's own phone, so it stays on the server: no member-facing
response may carry it, and the app never opens a wa.me link to it.
"""
import json
import re
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from content import GYM_INFO  # noqa: E402

TIMEOUT = 30
ROOT = Path(__file__).resolve().parents[2]


class TestNumberIsUsable:
    """The relay's default recipient, so Meta has to accept it."""

    def test_digits_only(self):
        assert re.fullmatch(r"\d{8,15}", GYM_INFO["whatsapp"])

    def test_international(self):
        """A local 04… number is not a WhatsApp address."""
        assert GYM_INFO["whatsapp"].startswith("61")


class TestNumberStaysPrivate:
    def _digits(self):
        # The distinctive tail, so any formatting of the number is caught.
        return GYM_INFO["whatsapp"][-9:]

    def test_not_in_gym_info(self, api, member_auth):
        r = requests.get(f"{api}/member/gym", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        flat = re.sub(r"\D", "", json.dumps(r.json()))
        assert self._digits() not in flat
        assert not any(k.startswith("whatsapp") for k in r.json()["gym"])

    def test_not_in_coach_chat(self, api, member_auth):
        r = requests.get(f"{api}/member/coach-chat", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        assert self._digits() not in re.sub(r"\D", "", json.dumps(r.json()))

    def test_app_never_links_out_to_whatsapp(self):
        """Sending must stay in the app: no wa.me hand-off anywhere a member can reach."""
        for f in (ROOT / "frontend" / "app").rglob("*.tsx"):
            assert "wa.me" not in f.read_text(encoding="utf-8"), f"{f.name} links out to WhatsApp"

    def test_requires_auth(self, api):
        assert requests.get(f"{api}/member/gym", timeout=TIMEOUT).status_code == 401


class TestBusinessApiIsGone:
    """The old opt-in marketing build's routes must not linger alongside the chat relay."""

    def test_opt_in_endpoint_removed(self, api, member_auth):
        r = requests.post(f"{api}/member/whatsapp/opt-in", json={},
                          headers=member_auth["headers"], timeout=TIMEOUT)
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

    def test_old_in_app_thread_is_gone(self, api, member_auth):
        """The old in-app thread no coach opened stays removed; coach chat replaced it."""
        r = requests.get(f"{api}/member/chat", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 404
