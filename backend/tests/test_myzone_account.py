"""Finding the member's account id in whatever shape MyZone sends.

The token exchange works. The next call does not: MyZone answers
GET /accounts with 200 and we find no accountId, so the member is told we
cannot work out which account to read.

Two jobs here. Cope with the shapes an API plausibly returns instead of
failing on the one we guessed, and describe what came back by its field names
so the next failure is evidence rather than a conclusion.
"""
import myzone


class TestFindingTheId:
    def test_the_documented_field(self):
        assert myzone.account_id_of({"accountId": "A123"}) == "A123"

    def test_the_other_names_an_api_might_use(self):
        for field in ("account_id", "id", "userId", "user_id", "memberId", "member_id"):
            assert myzone.account_id_of({field: "A123"}) == "A123", field

    def test_the_documented_name_wins_when_several_are_present(self):
        """An id and an accountId in one object are not the same thing."""
        assert myzone.account_id_of({"id": "wrong", "accountId": "right"}) == "right"

    def test_a_numeric_id_becomes_a_string(self):
        """It goes into a URL path, so the type matters."""
        assert myzone.account_id_of({"accountId": 8812}) == "8812"

    def test_nothing_usable_is_none(self):
        for acct in ({}, {"firstname": "Sam"}, {"accountId": ""}, {"accountId": None}):
            assert myzone.account_id_of(acct) is None, acct


class TestDescribingTheResponse:
    """Field names only. An /accounts response carries somebody's name and gym,
    and a diagnostics table is no place for it."""

    def test_it_names_the_keys_not_the_values(self):
        out = myzone.describe({"items": [{"accountId": "A1", "firstname": "Elissa",
                                          "surname": "P", "gym": "Mitcham"}]})
        assert "accountId" in out and "firstname" in out
        for value in ("A1", "Elissa", "Mitcham"):
            assert value not in out, f"{value} leaked into the description"

    def test_an_empty_list_is_visible_as_empty(self):
        """Which points at scopes rather than at a renamed field."""
        assert "0 item" in myzone.describe({"items": []})

    def test_a_different_envelope_is_named(self):
        assert "data: 1 item" in myzone.describe({"data": [{"id": "x"}]})

    def test_a_bare_list_is_described(self):
        out = myzone.describe([{"accountId": "A1"}])
        assert "a list of 1" in out and "accountId" in out

    def test_an_unexpected_body_does_not_explode(self):
        for body in (None, "", 0, [], {}, "a string"):
            assert isinstance(myzone.describe(body), str)


class TestTheIdComesFromTheToken:
    """MyZone support: /accounts is for the facility owner role, so a member's
    token gets an empty list. The member's accountId is the access token's
    `sub` claim, and /moves/{sub} works with it."""

    @staticmethod
    def token(**claims):
        import jwt
        return jwt.encode(claims, "a-test-key-that-is-not-myzones-own-signing-key", algorithm="HS256")

    def test_the_sub_claim_is_the_account_id(self):
        account, _ = myzone.account_from_token(self.token(sub="a1b2-c3"))
        assert myzone.account_id_of(account) == "a1b2-c3"

    def test_a_numeric_sub_becomes_a_string(self):
        """It goes into the /moves path."""
        account, _ = myzone.account_from_token(self.token(sub=8812))
        assert myzone.account_id_of(account) == "8812"

    def test_profile_claims_give_the_name(self):
        account, _ = myzone.account_from_token(
            self.token(sub="x", given_name="Sam", family_name="Lee"))
        assert myzone.account_name(account) == "Sam Lee"

    def test_no_name_claims_still_connects(self):
        account, _ = myzone.account_from_token(self.token(sub="x"))
        assert myzone.account_name(account) == "MyZone account"

    def test_an_expired_token_still_says_whose_it_is(self):
        """Reading it is not trusting it: MyZone checks the token on every call."""
        account, _ = myzone.account_from_token(self.token(sub="x", exp=1))
        assert myzone.account_id_of(account) == "x"

    def test_no_sub_is_no_account(self):
        account, shape = myzone.account_from_token(self.token(scope="read:moves"))
        assert account == {}
        assert "scope" in shape

    def test_the_shape_names_claims_not_values(self):
        _, shape = myzone.account_from_token(self.token(sub="a1b2", given_name="Elissa"))
        assert "sub" in shape and "given_name" in shape
        for value in ("a1b2", "Elissa"):
            assert value not in shape, f"{value} leaked into the description"

    def test_something_that_is_not_a_jwt(self):
        for raw in (None, "", "opaque-token", "a.b.c"):
            account, shape = myzone.account_from_token(raw)
            assert account == {} and "not a readable JWT" in shape, raw


class TestAPendingConnectionIsKept:
    """An empty /accounts used to throw away a working access token and fail
    the whole connection, so the member started again for something they could
    not affect - and every question about why cost somebody another sign-in.

    The token is the valuable part and it is valid: the member authorised us
    and the exchange succeeded. Only one lookup came back empty, and it may not
    stay empty.
    """

    def test_a_pending_connection_is_still_a_connection(self, api, member_auth):
        """Whatever the state, status must not claim it failed."""
        import requests
        r = requests.get(f"{api}/member/myzone/status",
                         headers=member_auth["headers"], timeout=30)
        assert r.status_code == 200, r.text
        body = r.json()
        if body.get("connected"):
            # Connected with no account id yet is "pending", not an error.
            assert "pending" in body
            if body["pending"]:
                assert body["pending_note"]
                assert "nothing for you to do" in body["pending_note"].lower()

    def test_sessions_explains_a_pending_connection(self, api, member_auth):
        """409 rather than a generic failure, and worded for a member who can
        do nothing about it."""
        import requests
        r = requests.get(f"{api}/member/myzone/sessions",
                         headers=member_auth["headers"], timeout=60)
        assert r.status_code in (200, 404, 409), r.text
        if r.status_code == 409:
            detail = r.json()["detail"].lower()
            assert "reconnect" not in detail, "do not send them round the loop again"
            assert "nothing for you to do" in detail

    def test_the_probe_reports_pending_connections(self, api, admin_auth):
        """The point of keeping the token: the lookup can be retried without a
        person signing in."""
        import requests
        r = requests.get(f"{api}/admin/myzone/accounts",
                         headers=admin_auth["headers"], timeout=90)
        assert r.status_code == 200, r.text
        assert "pending_connections" in r.json()

    def test_only_an_owner_can_probe(self, api, member_auth):
        import requests
        r = requests.get(f"{api}/admin/myzone/accounts",
                         headers=member_auth["headers"], timeout=60)
        assert r.status_code == 403


class TestMovesNeedAStartDate:
    """/moves/{id} answers 400 {"error":"No provided start"} without a window,
    and MyZone's docs do not say which date format it wants."""

    @staticmethod
    def fake_myzone(monkeypatch, accepts):
        """A /moves that only takes start dates of one format; records each call."""
        import asyncio
        calls = []

        async def fake_get(token, path, params=None):
            calls.append(dict(params or {}))
            start = (params or {}).get("start")
            if start is None:
                raise myzone.ProviderError(502, "MyZone could not return your data",
                                           f"GET {path} HTTP 400: No provided start")
            kind = ("epoch" if isinstance(start, int) else
                    "datetime" if "T" in str(start) else "date")
            if kind != accepts:
                raise myzone.ProviderError(502, "MyZone could not return your data",
                                           f"GET {path} HTTP 400: bad start")
            return {"items": [{"moveId": "old", "start": "2026-10-01T07:00:00Z"},
                              {"moveId": "new", "start": "2026-10-17T07:00:00Z"}]}

        monkeypatch.setattr(myzone, "_get", fake_get)
        monkeypatch.setattr(myzone, "_accepted_date_format", None)
        return calls, lambda: asyncio.run(myzone.list_moves("tok", "acct-1"))

    def test_a_start_and_end_are_always_sent(self, monkeypatch):
        calls, run = self.fake_myzone(monkeypatch, accepts="date")
        run()
        assert "start" in calls[0] and "end" in calls[0]

    def test_the_window_is_the_last_ninety_days(self):
        from datetime import datetime, timezone
        w = myzone.moves_window("date", now=datetime(2026, 10, 18, tzinfo=timezone.utc))
        assert w == {"start": "2026-07-20", "end": "2026-10-19"}

    def test_each_format_is_tried_until_one_is_accepted(self, monkeypatch):
        for fmt in myzone.DATE_FORMATS:
            calls, run = self.fake_myzone(monkeypatch, accepts=fmt)
            assert run(), fmt
            assert len(calls) == myzone.DATE_FORMATS.index(fmt) + 1

    def test_the_accepted_format_is_remembered(self, monkeypatch):
        calls, run = self.fake_myzone(monkeypatch, accepts="epoch")
        run()
        calls.clear()
        run()
        assert len(calls) == 1, "the second request should go straight to the known format"

    def test_newest_session_first(self, monkeypatch):
        _, run = self.fake_myzone(monkeypatch, accepts="date")
        assert [m["moveId"] for m in run()] == ["new", "old"]

    def test_a_real_failure_is_not_retried(self, monkeypatch):
        import asyncio
        import pytest
        calls = []

        async def refuses(token, path, params=None):
            calls.append(params)
            raise myzone.ProviderError(502, "MyZone could not return your data",
                                       f"GET {path} HTTP 403: forbidden")

        monkeypatch.setattr(myzone, "_get", refuses)
        monkeypatch.setattr(myzone, "_accepted_date_format", None)
        with pytest.raises(myzone.ProviderError):
            asyncio.run(myzone.list_moves("tok", "acct-1"))
        assert len(calls) == 1
