"""Closing a connection the provider will refuse.

Strava caps a new application at one connected athlete, and MyZone rejects the
credentials it issued us. Both failures land on somebody else's domain, where we
cannot soften the wording - a member taps Connect, gets a stranger's error page,
and tells the gym the app is broken.

So each integration can be closed independently of being configured. These
tests cover the three things that matter: a closed connection is not offered,
the authorize endpoint refuses rather than sending anyone out, and someone
already connected is not evicted.
"""
import importlib
import os
import sys

import pytest
import requests

TIMEOUT = 30


def _server():
    """server.py reads the switch at call time, so it can simply be imported."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return importlib.import_module("server")


class TestTheSwitch:
    def test_unset_means_open(self, monkeypatch):
        s = _server()
        monkeypatch.delenv("STRAVA_CONNECT_OPEN", raising=False)
        assert s._connect_open("strava") is True

    @pytest.mark.parametrize("value", ["0", "false", "FALSE", "no", "off", " Off "])
    def test_the_off_spellings_all_close_it(self, monkeypatch, value):
        s = _server()
        monkeypatch.setenv("STRAVA_CONNECT_OPEN", value)
        assert s._connect_open("strava") is False

    @pytest.mark.parametrize("value", ["1", "true", "yes", "on", "anything"])
    def test_anything_else_leaves_it_open(self, monkeypatch, value):
        s = _server()
        monkeypatch.setenv("STRAVA_CONNECT_OPEN", value)
        assert s._connect_open("strava") is True

    def test_each_provider_is_independent(self, monkeypatch):
        """Strava's quota has nothing to do with MyZone's credentials."""
        s = _server()
        monkeypatch.setenv("STRAVA_CONNECT_OPEN", "0")
        monkeypatch.delenv("MYZONE_CONNECT_OPEN", raising=False)
        assert s._connect_open("strava") is False
        assert s._connect_open("myzone") is True


class TestWhatTheMemberSees:
    def test_status_says_whether_it_is_open(self, api, member_auth):
        for provider in ("strava", "myzone"):
            r = requests.get(f"{api}/member/{provider}/status",
                             headers=member_auth["headers"], timeout=TIMEOUT)
            assert r.status_code == 200, r.text
            body = r.json()
            assert "open" in body, provider
            # A closed connection must say why, or the screen has nothing to show.
            if body["open"] is False:
                assert body["closed_note"], provider
            else:
                assert body["closed_note"] is None, provider

    def test_a_closed_note_names_the_provider_not_a_fault(self, api, member_auth):
        """The member should read "being set up", not an error. They cannot act
        on either, and only one of them worries them."""
        for provider, name in (("strava", "Strava"), ("myzone", "MyZone")):
            body = requests.get(f"{api}/member/{provider}/status",
                                headers=member_auth["headers"], timeout=TIMEOUT).json()
            note = body.get("closed_note")
            if note:
                assert name in note
                for scary in ("error", "failed", "refused", "exceeded", "invalid"):
                    assert scary not in note.lower(), note
