"""Coach chat: members message in the app, coaches answer in WhatsApp.

Three layers, each run where it can be:

  * The relay's rules (numbers, the 24-hour window, Meta's template limits,
    signature checks) are pure functions and always run.
  * The API's guards run against whatever server the suite points at.
  * The full round trip - member sends, Meta delivers, coach swipes to reply,
    reply lands in the member's chat - needs Meta. It runs against a fake of
    Meta's API started here, and only when the local server was started
    pointing at it, so this suite can never put a real message on a real
    coach's phone:

        WHATSAPP_PHONE_NUMBER_ID=test-phone WHATSAPP_ACCESS_TOKEN=test-token
        WHATSAPP_APP_SECRET=test-secret WHATSAPP_VERIFY_TOKEN=test-verify
        WHATSAPP_GRAPH_BASE=http://127.0.0.1:8765  uvicorn server:app ...

    then run pytest with WHATSAPP_FAKE_GRAPH=1 WHATSAPP_TEST_APP_SECRET=test-secret.

Round-trip messages go to a throwaway account deleted afterwards, never to the demo member.
"""
import hashlib
import hmac
import json
import os
import sys
import threading
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import whatsapp  # noqa: E402

TIMEOUT = 30
QA = ("qa_member@hyperfit.com.au", "Qa1234#pass")
COACH = "61409732117"
FAKE_PORT = 8765


# ----------------------------------------------------------------------------
# The relay's rules
# ----------------------------------------------------------------------------

class TestNumbers:
    @pytest.mark.parametrize("raw", ["0409 732 117", "+61 409 732 117", "61409732117", "0061409732117"])
    def test_the_shapes_people_type_all_become_e164(self, raw):
        assert whatsapp.normalise_msisdn(raw) == COACH

    @pytest.mark.parametrize("raw", ["", "abc", "12"])
    def test_nonsense_is_refused_rather_than_guessed(self, raw):
        with pytest.raises(Exception):
            whatsapp.normalise_msisdn(raw)


class TestServiceWindow:
    def test_closed_when_the_coach_has_never_written(self):
        assert not whatsapp.in_service_window(None)

    def test_open_within_24_hours(self):
        seen = (datetime.now(timezone.utc) - timedelta(hours=23, minutes=59)).isoformat()
        assert whatsapp.in_service_window(seen)

    def test_closed_after_24_hours(self):
        seen = (datetime.now(timezone.utc) - timedelta(hours=24, minutes=1)).isoformat()
        assert not whatsapp.in_service_window(seen)

    def test_garbage_timestamp_counts_as_closed(self):
        assert not whatsapp.in_service_window("yesterday-ish")


class TestMessageShapes:
    def test_template_values_have_no_newlines_or_runs_of_spaces(self):
        """Meta rejects the whole send if a template value contains either."""
        out = whatsapp.template_param("line one\n\nline two\t\tand     more")
        assert "\n" not in out and "\t" not in out and "    " not in out
        assert out == "line one line two and more"

    def test_template_values_are_capped(self):
        assert len(whatsapp.template_param("x" * 5000)) <= 900

    def test_free_text_names_the_member_and_says_how_to_reply(self):
        body = whatsapp.relay_text("Sam Carter", "Can I move Thursday?")
        assert "Sam Carter" in body and "Can I move Thursday?" in body and "reply to Sam" in body

    def test_the_name_comes_first(self):
        """One business number for every member: the name is how the coach tells them apart."""
        body = whatsapp.relay_text("Sam Carter", "Can I move Thursday?")
        assert body.splitlines()[0].startswith("👤 *Sam Carter*")

    def test_a_missing_name_still_reads_sensibly(self):
        body = whatsapp.relay_text("", "Hello?")
        assert body.splitlines()[0].startswith("👤 *A member*") and "reply to A" in body


class TestWebhookParsing:
    def test_reply_context_is_kept(self):
        """The quoted message id is the only safe way to know who a reply is for."""
        payload = {"entry": [{"changes": [{"value": {"messages": [{
            "from": COACH, "id": "wamid.in", "type": "text", "text": {"body": "Yes"},
            "context": {"id": "wamid.out"}}]}}]}]}
        msg = whatsapp.parse_webhook(payload)["messages"][0]
        assert msg["context_id"] == "wamid.out" and msg["text"] == "Yes"

    def test_statuses_are_flattened(self):
        payload = {"entry": [{"changes": [{"value": {"statuses": [{"id": "wamid.out", "status": "read"}]}}]}]}
        assert whatsapp.parse_webhook(payload)["statuses"] == [{"id": "wamid.out", "status": "read"}]

    def test_the_contact_number_is_kept(self):
        payload = {"entry": [{"changes": [{"value": {
            "contacts": [{"wa_id": COACH}],
            "messages": [{"from": COACH, "id": "wamid.in", "type": "text", "text": {"body": "Yes"}}]}}]}]}
        assert whatsapp.parse_webhook(payload)["messages"][0]["wa_id"] == COACH

    def test_a_username_sender_is_still_the_coach(self):
        """With WhatsApp usernames `from` can be a user id; the number is then
        only in the contact's wa_id."""
        payload = {"entry": [{"changes": [{"value": {
            "contacts": [{"wa_id": COACH, "user_id": "US.134912"}],
            "messages": [{"from": "US.134912", "id": "wamid.in", "type": "text",
                          "text": {"body": "Yes"}}]}}]}]}
        assert whatsapp.sender_of(whatsapp.parse_webhook(payload)["messages"][0]) == COACH

    def test_a_user_id_is_never_read_as_a_number(self):
        assert whatsapp.sender_of({"from": "US.13491208655302741918", "wa_id": None}) is None

    def test_the_number_from_is_preferred(self):
        assert whatsapp.sender_of({"from": COACH, "wa_id": "61400000000"}) == COACH

    def test_a_masked_number_shows_only_its_end(self):
        assert whatsapp.masked("61409732117") == "...117"
        assert whatsapp.masked(None) == "(none)"

    def test_empty_or_odd_payloads_do_not_raise(self):
        for payload in ({}, {"entry": None}, {"entry": [{"changes": [{"value": None}]}]}):
            assert whatsapp.parse_webhook(payload) == {"messages": [], "statuses": []}


class TestWhoIsWaiting:
    """Who a plain coach reply could be for. Pure, so no server is needed."""

    @staticmethod
    def msg(member, frm, status="read", hours_ago=1):
        from datetime import datetime, timedelta, timezone
        at = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()
        return {"member_id": member, "from": frm, "status": status, "created_at": at}

    def waiting(self, *msgs):
        import server
        return [m["member_id"] for m in server.members_awaiting_reply(list(msgs))]

    def test_a_member_whose_last_message_is_unanswered_is_waiting(self):
        assert self.waiting(self.msg("sam", "member")) == ["sam"]

    def test_an_answered_member_is_not(self):
        assert self.waiting(self.msg("sam", "member", hours_ago=2), self.msg("sam", "coach", "received")) == []

    def test_a_message_that_never_reached_the_coach_does_not_count(self):
        for status in ("queued", "failed", "sending"):
            assert self.waiting(self.msg("sam", "member", status)) == [], status

    def test_an_old_message_does_not_count(self):
        assert self.waiting(self.msg("sam", "member", hours_ago=30)) == []

    def test_several_are_listed_newest_first(self):
        assert self.waiting(self.msg("sam", "member", hours_ago=3),
                            self.msg("priya", "member", hours_ago=1)) == ["priya", "sam"]

    def test_the_tip_names_who_is_waiting(self):
        assert whatsapp.which_member(["Sam", "Priya"]).startswith("Sam and Priya are waiting")
        assert whatsapp.which_member([]) == whatsapp.HOW_TO_REPLY
        assert whatsapp.sent_to("Sam") == "✓ Sent to Sam in the HYPERFIT360 app."


class TestSignature:
    def test_a_correct_signature_passes(self, monkeypatch):
        monkeypatch.setenv("WHATSAPP_APP_SECRET", "s3cret")
        body = b'{"entry": []}'
        sig = "sha256=" + hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
        assert whatsapp.verify_signature(body, sig)

    def test_a_tampered_body_fails(self, monkeypatch):
        monkeypatch.setenv("WHATSAPP_APP_SECRET", "s3cret")
        sig = "sha256=" + hmac.new(b"s3cret", b'{"entry": []}', hashlib.sha256).hexdigest()
        assert not whatsapp.verify_signature(b'{"entry": [1]}', sig)

    def test_no_secret_configured_trusts_nothing(self, monkeypatch):
        monkeypatch.delenv("WHATSAPP_APP_SECRET", raising=False)
        assert not whatsapp.verify_signature(b"{}", "sha256=anything")


# ----------------------------------------------------------------------------
# API guards, on any server
# ----------------------------------------------------------------------------

@pytest.fixture(scope="module")
def qa(api):
    r = requests.post(f"{api}/auth/login", json={"email": QA[0], "password": QA[1]}, timeout=TIMEOUT)
    if r.status_code != 200:
        pytest.skip("no QA account on this backend to write messages to")
    return {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}, "user": r.json()["user"]}


class TestGuards:
    def test_requires_auth(self, api):
        assert requests.get(f"{api}/member/coach-chat", timeout=TIMEOUT).status_code == 401
        assert requests.post(f"{api}/member/coach-chat", json={"text": "hi"}, timeout=TIMEOUT).status_code == 401

    def test_thread_shape(self, api, member_auth):
        d = requests.get(f"{api}/member/coach-chat", headers=member_auth["headers"], timeout=TIMEOUT).json()
        assert isinstance(d["messages"], list) and isinstance(d["live"], bool)
        assert "whatsapp" not in d, "the coach's number must never reach a member's app"

    @pytest.mark.parametrize("text", ["", "x" * 1001])
    def test_empty_and_oversized_messages_are_refused(self, api, qa, text):
        r = requests.post(f"{api}/member/coach-chat", json={"text": text}, headers=qa["headers"], timeout=TIMEOUT)
        assert r.status_code == 422

    def test_whitespace_only_is_refused(self, api, qa):
        r = requests.post(f"{api}/member/coach-chat", json={"text": "   "}, headers=qa["headers"], timeout=TIMEOUT)
        assert r.status_code == 400

    def test_retrying_someone_elses_message_is_not_found(self, api, qa):
        r = requests.post(f"{api}/member/coach-chat/cc_notyours/retry", headers=qa["headers"], timeout=TIMEOUT)
        assert r.status_code == 404

    def test_unsigned_webhook_is_refused(self, base_url):
        r = requests.post(f"{base_url}/webhook/whatsapp", json={"entry": []}, timeout=TIMEOUT)
        assert r.status_code == 403

    def test_only_an_admin_reads_the_inbound_trail(self, api, member_auth):
        r = requests.get(f"{api}/admin/whatsapp/inbound", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 403
        r = requests.post(f"{api}/admin/whatsapp/subscribe?waba=12345678",
                          headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 403

    def test_forged_signature_is_refused(self, base_url):
        r = requests.post(f"{base_url}/webhook/whatsapp", data=b'{"entry": []}', timeout=TIMEOUT,
                          headers={"X-Hub-Signature-256": "sha256=" + "0" * 64,
                                   "Content-Type": "application/json"})
        assert r.status_code == 403

    def test_handshake_with_the_wrong_token_fails(self, base_url):
        r = requests.get(f"{base_url}/webhook/whatsapp", timeout=TIMEOUT,
                         params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "42"})
        assert r.status_code in (403, 503)


@pytest.fixture(scope="session")
def base_url(api):
    return api[: -len("/api")]


class TestQueuedWhileOff:
    """Before WhatsApp is connected, sending still works from the member's side:
    the message is kept, and goes to the coach once the relay is switched on."""

    def test_send_is_accepted_and_queued(self, api, chatter):
        if _thread(api, chatter)["live"]:
            pytest.skip("relay is on here, so nothing queues")
        text = f"queued while off {uuid.uuid4().hex[:6]}"
        r = requests.post(f"{api}/member/coach-chat", json={"text": text},
                          headers=chatter["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        assert r.json()["message"]["status"] == "queued" and "error" not in r.json()
        mine = [m for m in _thread(api, chatter)["messages"] if m["text"] == text]
        assert len(mine) == 1 and mine[0]["status"] == "queued"

    def test_retrying_a_waiting_message_changes_nothing(self, api, chatter):
        if _thread(api, chatter)["live"]:
            pytest.skip("relay is on here, so nothing queues")
        waiting = [m for m in _thread(api, chatter)["messages"] if m["status"] == "queued"]
        r = requests.post(f"{api}/member/coach-chat/{waiting[0]['id']}/retry",
                          headers=chatter["headers"], timeout=TIMEOUT)
        assert r.status_code == 200 and r.json()["message"]["status"] == "queued"


# ----------------------------------------------------------------------------
# Round trip against a fake of Meta's API
# ----------------------------------------------------------------------------

class _FakeGraph(BaseHTTPRequestHandler):
    sent: list = []
    fail_next: list = []            # queue of (status, error_code) to return

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if _FakeGraph.fail_next:
            status, code = _FakeGraph.fail_next.pop(0)
            out = {"error": {"code": code, "message": f"fake failure {code}"}}
        else:
            status = 200
            wamid = f"wamid.fake.{uuid.uuid4().hex[:10]}"
            body["_wamid"] = wamid
            _FakeGraph.sent.append(body)
            out = {"messages": [{"id": wamid}]}
        raw = json.dumps(out).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="class")
def fake_graph():
    if os.environ.get("WHATSAPP_FAKE_GRAPH") != "1" or not os.environ.get("WHATSAPP_TEST_APP_SECRET"):
        pytest.skip("round trip needs the local server started against the fake Graph API (see module docstring)")
    server = HTTPServer(("127.0.0.1", FAKE_PORT), _FakeGraph)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    _FakeGraph.sent.clear()
    _FakeGraph.fail_next.clear()
    yield _FakeGraph
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="class")
def chatter(api):
    """A throwaway member per run.

    Chat has a flood limit per member, so reusing one account across runs trips
    it by the third. Deleting the account afterwards also exercises deletion
    taking its coach messages with it.
    """
    email = f"chat_{uuid.uuid4().hex[:8]}@example.com"
    password = "ChatTest123#"
    r = requests.post(f"{api}/auth/register", timeout=TIMEOUT,
                      json={"email": email, "password": password, "name": "Chat Tester"})
    assert r.status_code == 200, r.text
    who = {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}, "user": r.json()["user"]}
    yield who
    had_messages = bool(_thread(api, who)["messages"])
    d = requests.delete(f"{api}/member/account", headers=who["headers"], timeout=TIMEOUT,
                        json={"confirm": "DELETE", "password": password})
    assert d.status_code == 200, d.text
    if had_messages:
        assert d.json()["deleted"].get("coach_messages"), "deletion left coach messages behind"


def _hook(base_url, payload):
    raw = json.dumps(payload).encode()
    secret = os.environ["WHATSAPP_TEST_APP_SECRET"].encode()
    sig = "sha256=" + hmac.new(secret, raw, hashlib.sha256).hexdigest()
    return requests.post(f"{base_url}/webhook/whatsapp", data=raw, timeout=TIMEOUT,
                         headers={"X-Hub-Signature-256": sig, "Content-Type": "application/json"})


def _inbound(frm, text, context=None, mtype="text"):
    m = {"from": frm, "id": f"wamid.in.{uuid.uuid4().hex[:10]}", "type": mtype}
    if mtype == "text":
        m["text"] = {"body": text}
    if context:
        m["context"] = {"id": context}
    return {"entry": [{"changes": [{"value": {"messages": [m]}}]}]}, m["id"]


def _status(wamid, status):
    return {"entry": [{"changes": [{"value": {"statuses": [{"id": wamid, "status": status}]}}]}]}


def _thread(api, qa):
    return requests.get(f"{api}/member/coach-chat", headers=qa["headers"], timeout=TIMEOUT).json()


def _send(api, qa, text):
    r = requests.post(f"{api}/member/coach-chat", json={"text": text}, headers=qa["headers"], timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()


class TestRoundTrip:
    """One class, so xdist keeps every step on the worker that owns the fake."""

    def test_a_member_message_reaches_the_coach(self, api, chatter, fake_graph):
        assert _thread(api, chatter)["live"], "server is not configured against the fake"
        text = f"Can I move Thursday? {uuid.uuid4().hex[:6]}"
        out = _send(api, chatter, text)
        assert out["message"]["status"] == "sent" and "error" not in out

        sent = fake_graph.sent[-1]
        assert sent["to"] == COACH
        if sent["type"] == "template":
            params = [p["text"] for p in sent["template"]["components"][0]["parameters"]]
            assert params == [chatter["user"]["name"], text]
        else:
            assert text in sent["text"]["body"] and chatter["user"]["name"] in sent["text"]["body"]

    def test_receipts_move_forward_only(self, api, chatter, fake_graph, base_url):
        out = _send(api, chatter, f"receipt check {uuid.uuid4().hex[:6]}")
        wamid = fake_graph.sent[-1]["_wamid"]
        for st in ("delivered", "read", "delivered"):         # the last one arrives late
            assert _hook(base_url, _status(wamid, st)).status_code == 200
        mine = next(m for m in _thread(api, chatter)["messages"] if m["id"] == out["message"]["id"])
        assert mine["status"] == "read"

    def test_a_swipe_reply_lands_in_that_members_chat(self, api, chatter, fake_graph, base_url, member_auth):
        _send(api, chatter, f"question {uuid.uuid4().hex[:6]}")
        wamid = fake_graph.sent[-1]["_wamid"]
        reply = f"Sure, Friday works {uuid.uuid4().hex[:6]}"
        payload, _ = _inbound(COACH, reply, context=wamid)
        assert _hook(base_url, payload).status_code == 200

        msgs = _thread(api, chatter)["messages"]
        assert any(m["from"] == "coach" and m["text"] == reply for m in msgs)
        # and nobody else's
        other = _thread(api, member_auth)["messages"]
        assert not any(m["text"] == reply for m in other)

    def test_a_reply_from_a_username_account_still_lands(self, api, chatter, fake_graph, base_url):
        """A coach with a WhatsApp username: `from` is a user id, the number is in contacts."""
        _send(api, chatter, f"username check {uuid.uuid4().hex[:6]}")
        wamid = fake_graph.sent[-1]["_wamid"]
        reply = f"from a username {uuid.uuid4().hex[:6]}"
        payload, _ = _inbound("US.13491208655302741918", reply, context=wamid)
        payload["entry"][0]["changes"][0]["value"]["contacts"] = [{"wa_id": COACH}]
        assert _hook(base_url, payload).status_code == 200
        assert any(m["from"] == "coach" and m["text"] == reply for m in _thread(api, chatter)["messages"])

    def test_the_admin_trail_says_what_happened_without_the_text(self, api, admin_auth):
        r = requests.get(f"{api}/admin/whatsapp/inbound", headers=admin_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        events = r.json()["events"]
        assert any(e["outcome"] == "relayed_to_member" for e in events)
        assert all("text" not in e and COACH not in json.dumps(e) for e in events)

    def test_meta_retrying_a_webhook_does_not_duplicate_the_reply(self, api, chatter, fake_graph, base_url):
        _send(api, chatter, f"dup check {uuid.uuid4().hex[:6]}")
        wamid = fake_graph.sent[-1]["_wamid"]
        reply = f"once only {uuid.uuid4().hex[:6]}"
        payload, _ = _inbound(COACH, reply, context=wamid)
        _hook(base_url, payload)
        _hook(base_url, payload)
        assert sum(m["text"] == reply for m in _thread(api, chatter)["messages"]) == 1

    def test_a_plain_reply_goes_to_the_only_member_waiting(self, api, chatter, fake_graph, base_url):
        """Not quite swiping is easy on a phone. With one member waiting there is
        nobody else the reply could be for - and the coach is told where it went."""
        _send(api, chatter, f"only one waiting {uuid.uuid4().hex[:6]}")
        reply = f"plain reply {uuid.uuid4().hex[:6]}"
        before = len(fake_graph.sent)
        payload, _ = _inbound(COACH, reply)
        assert _hook(base_url, payload).status_code == 200
        told = fake_graph.sent[before:]
        assert told and told[-1]["to"] == COACH
        body = told[-1]["text"]["body"]
        if not body.startswith("✓ Sent to"):
            pytest.skip("other members are waiting on this server, so the reply is rightly not routed")
        assert "Chat" in body, "the confirmation names who it went to"
        assert any(m["from"] == "coach" and m["text"] == reply for m in _thread(api, chatter)["messages"])

    def test_with_several_waiting_a_plain_reply_is_not_guessed(self, api, chatter, fake_graph, base_url):
        """Routing it to the most recent member could hand one member's conversation
        to another. The coach is told who is waiting instead."""
        other_email, other_pw = f"chat_{uuid.uuid4().hex[:8]}@example.com", "ChatTest123#"
        r = requests.post(f"{api}/auth/register", timeout=TIMEOUT,
                          json={"email": other_email, "password": other_pw, "name": "Robin Other"})
        other = {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}
        try:
            _send(api, chatter, f"me first {uuid.uuid4().hex[:6]}")
            _send(api, other, f"me too {uuid.uuid4().hex[:6]}")
            reply = f"which one {uuid.uuid4().hex[:6]}"
            before = len(fake_graph.sent)
            payload, _ = _inbound(COACH, reply)
            assert _hook(base_url, payload).status_code == 200
            for who in (chatter, other):
                assert not any(m["text"] == reply for m in _thread(api, who)["messages"])
            body = fake_graph.sent[before:][-1]["text"]["body"]
            assert "Robin" in body and "Chat" in body and "swipe right" in body.lower()
        finally:
            requests.delete(f"{api}/member/account", headers=other["headers"], timeout=TIMEOUT,
                            json={"confirm": "DELETE", "password": other_pw})

    def test_a_stranger_cannot_write_into_a_members_chat(self, api, chatter, fake_graph, base_url):
        _send(api, chatter, f"stranger check {uuid.uuid4().hex[:6]}")
        wamid = fake_graph.sent[-1]["_wamid"]
        reply = f"not the coach {uuid.uuid4().hex[:6]}"
        payload, _ = _inbound("61400000999", reply, context=wamid)
        assert _hook(base_url, payload).status_code == 200
        assert not any(m["text"] == reply for m in _thread(api, chatter)["messages"])

    def test_once_the_coach_has_written_messages_go_as_free_text(self, api, chatter, fake_graph, base_url):
        # The replies above opened the 24-hour window.
        _send(api, chatter, f"window open {uuid.uuid4().hex[:6]}")
        assert fake_graph.sent[-1]["type"] == "text"

    def test_a_stale_window_falls_back_to_the_template(self, api, chatter, fake_graph):
        fake_graph.fail_next.append((400, whatsapp.ERR_REENGAGEMENT))
        out = _send(api, chatter, f"stale window {uuid.uuid4().hex[:6]}")
        assert out["message"]["status"] == "sent"
        assert fake_graph.sent[-1]["type"] == "template"

    def test_a_failed_send_is_kept_and_can_be_retried(self, api, chatter, fake_graph):
        fake_graph.fail_next.append((500, 1))         # an outage, not a window problem
        out = _send(api, chatter, f"retry me {uuid.uuid4().hex[:6]}")
        assert out["message"]["status"] == "failed" and out["error"]

        r = requests.post(f"{api}/member/coach-chat/{out['message']['id']}/retry",
                          headers=chatter["headers"], timeout=TIMEOUT)
        assert r.status_code == 200 and r.json()["message"]["status"] == "sent"

    def test_a_flood_of_messages_is_slowed_down(self, api, chatter, fake_graph):
        """A stuck send button, or someone abusing it, must not buzz a coach's phone all night."""
        codes = []
        for i in range(25):
            r = requests.post(f"{api}/member/coach-chat", json={"text": f"flood {i}"},
                              headers=chatter["headers"], timeout=TIMEOUT)
            codes.append(r.status_code)
            if r.status_code == 429:
                break
        assert codes[-1] == 429, codes
