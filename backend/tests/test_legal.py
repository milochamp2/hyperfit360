"""Legal documents, and whether the code keeps the promises they make.

Two halves, and the second matters more than the first.

The documents have to be reachable - Apple and Google both require a privacy
policy at a URL that opens in a browser with no account, and a member has to
be able to re-read what they agreed to.

Then: a privacy policy that promises something the code does not do is worse
than no policy. The deletion tests check the app actually erases what the
policy says it erases, including revoking the connected services.
"""
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import legal  # noqa: E402

TIMEOUT = 30
# The Community Guidelines went with the community feed: members no longer
# publish anything to each other, so there is nothing for them to govern.
SLUGS = ["privacy", "terms", "health"]


def _site(api: str) -> str:
    """The public site root - the documents sit outside /api on purpose."""
    return api[: -len("/api")] if api.endswith("/api") else api


class TestPublicPages:
    """No session, no app - this is what a store reviewer opens."""

    @pytest.mark.parametrize("slug", SLUGS)
    def test_each_document_is_publicly_readable(self, api, slug):
        r = requests.get(f"{_site(api)}/legal/{slug}", timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        assert "text/html" in r.headers.get("content-type", "")
        assert len(r.text) > 800, "a stub page will not satisfy app review"

    def test_the_page_needs_no_javascript_or_third_party(self, api):
        """Reviewers open these on locked-down networks."""
        body = requests.get(f"{_site(api)}/legal/privacy", timeout=TIMEOUT).text
        assert "<script" not in body.lower()
        assert "http://" not in body, "no insecure sub-resources"

    def test_documents_link_to_each_other(self, api):
        body = requests.get(f"{_site(api)}/legal/privacy", timeout=TIMEOUT).text
        for slug in ("terms", "health"):
            assert f"/legal/{slug}" in body

    def test_an_unknown_document_is_a_404_not_a_crash(self, api):
        r = requests.get(f"{_site(api)}/legal/nope", timeout=TIMEOUT)
        assert r.status_code == 404

    def test_the_bare_path_lands_somewhere_useful(self, api):
        r = requests.get(f"{_site(api)}/legal", timeout=TIMEOUT)
        assert r.status_code == 200
        assert "Privacy" in r.text


class TestInAppDocuments:
    def test_the_index_lists_every_document(self, api, member_auth):
        r = requests.get(f"{api}/legal", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        assert {d["slug"] for d in r.json()["documents"]} == set(SLUGS)

    @pytest.mark.parametrize("slug", SLUGS)
    def test_each_document_has_real_content(self, api, member_auth, slug):
        r = requests.get(f"{api}/legal/{slug}", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        doc = r.json()
        assert doc["title"] and doc["summary"] and doc["version"]
        assert len(doc["sections"]) >= 4
        assert all(s["heading"] and s["body"] for s in doc["sections"])


class TestPolicyAccuracy:
    """The policy describes this codebase, so these assert it stays true."""

    def test_the_privacy_policy_names_every_third_party_we_send_data_to(self):
        text = " ".join(p for s in legal.PRIVACY["sections"] for p in s["body"])
        for provider in ("Cloudinary", "MongoDB", "Render", "Anthropic",
                         "MyZone", "Apple", "Google"):
            assert provider in text, f"{provider} receives data but is not disclosed"

    def test_it_explains_how_to_delete_an_account(self):
        text = " ".join(p for s in legal.PRIVACY["sections"] for p in s["body"])
        assert "Delete Account" in text
        assert "access code screen" in text, "someone stuck at the gate must be told where deletion is"

    def test_it_names_the_regulator_people_can_complain_to(self):
        text = " ".join(p for s in legal.PRIVACY["sections"] for p in s["body"])
        assert "Australian Information Commissioner" in text

    def test_the_health_disclaimer_says_it_is_not_a_medical_device(self):
        """Guideline 1.4.1, and the actual liability exposure."""
        text = " ".join(p for s in legal.HEALTH["sections"] for p in s["body"])
        assert "not a medical device" in text
        assert "000" in text, "an emergency number belongs in a health disclaimer"

    def test_no_feed_is_promised_that_the_app_does_not_have(self):
        """The policies describe the app. There is no member-to-member feed."""
        text = " ".join(p for d in legal.DOCUMENTS.values() for s_ in d["sections"] for p in s_["body"])
        for phrase in ("community feed", "Community Guidelines", "other members' content"):
            assert phrase not in text, f"policies still mention {phrase!r}"

    def test_no_placeholders_remain_in_member_facing_text(self):
        """Shipping a policy that says '[ABN]' is worse than shipping none."""
        unfilled = [(d["slug"], p) for d in legal.DOCUMENTS.values()
                    for s in d["sections"] for p in s["body"]
                    if "[" in p and "]" in p]
        assert not unfilled, f"unfilled placeholders: {unfilled}"

    def test_the_operating_entity_is_named(self):
        """A privacy policy has to say who is accountable under it."""
        assert "Pty Ltd" in legal.ENTITY
        assert "ABN" in legal.ENTITY

    def test_the_abn_passes_its_checksum(self):
        """A mistyped ABN is invisible by eye and wrong in a legal document.

        ATO algorithm: subtract 1 from the first digit, apply the weightings,
        and a valid ABN sums to a multiple of 89.
        """
        import re
        digits = re.sub(r"\D", "", legal.ENTITY.split("ABN")[1])
        assert len(digits) == 11, f"an ABN is 11 digits, got {len(digits)}"

        weights = [10, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19]
        d = [int(c) for c in digits]
        d[0] -= 1
        assert sum(x * y for x, y in zip(d, weights)) % 89 == 0, \
            f"ABN {digits} fails the ATO checksum - check it on abr.business.gov.au"


class TestDeletionKeepsThePromise:
    """The policy says deletion revokes connected services. Prove it does."""

    def test_myzone_is_in_the_deletion_path(self):
        source = (Path(__file__).resolve().parents[1] / "server.py").read_text(encoding="utf-8")
        start = source.index('@api.delete("/member/account")')
        body = source[start:start + 4000]
        assert "myzone.revoke" in body, \
            "deletion must revoke MyZone, not just forget the token"
        assert "myzone_accounts" in body and "myzone_pkce" in body

    def test_old_strava_rows_are_still_cleared(self):
        """Strava was removed, but accounts linked while it existed still hold rows."""
        source = (Path(__file__).resolve().parents[1] / "server.py").read_text(encoding="utf-8")
        start = source.index('@api.delete("/member/account")')
        body = source[start:start + 4000]
        assert "strava_accounts" in body

    def test_every_member_keyed_collection_is_deleted_or_anonymised(self):
        """A collection added later and forgotten here leaves data behind."""
        import re
        source = (Path(__file__).resolve().parents[1] / "server.py").read_text(encoding="utf-8")

        keyed = set(re.findall(
            r'db\.([a-z_]+)\.[a-z_]+\(\{"(?:member_id|author_id|reporter_id)"', source))

        listed = set(re.findall(
            r'"([a-z_]+)"',
            source[source.index("MEMBER_DATA_COLLECTIONS = ["):
                   source.index("]", source.index("MEMBER_DATA_COLLECTIONS = ["))]))

        start = source.index('@api.delete("/member/account")')
        deletion = source[start:start + 4000]
        handled = listed | {c for c in keyed if c in deletion}

        missed = sorted(keyed - handled)
        assert not missed, (
            f"these hold member data but deletion never touches them: {missed}"
        )
