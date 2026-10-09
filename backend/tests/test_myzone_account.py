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
