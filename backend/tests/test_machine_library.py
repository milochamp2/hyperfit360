"""The floor's machines, and the exercises a member is actually offered.

The rule worth testing is the gate. Several exercises in the library only work
if a particular attachment exists, or if the manufacturer permits one-armed
use. Offering a single-leg press to a 15-year-old because a document listed it
is the failure this is here to prevent, so these tests check that an
unconfirmed exercise stays out of the member's picker, that a coach can let it
in, and - just as important - that a coach can take it back out when an
attachment goes missing.
"""
import pytest

from machines import MACHINES, MACHINE_EXERCISES, MACHINE_EXERCISE_DOCS

# Four exercises that depend on something a coach has to confirm: one-armed use
# on a machine the manufacturer may not allow it on, a rope, a bench, a wide bar.
GATED = ["ex_lp04", "ex_ca17", "ex_sm07", "ex_cr02"]


def _member_ids(s, member_auth):
    r = s.get(f"{s.api}/member/exercises", headers=member_auth["headers"], timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(autouse=True)
def _api_on_session(s, api):
    """The helpers below read the base URL off the session."""
    s.api = api


# ---- the library itself ---------------------------------------------------
def test_library_is_the_document():
    """Eight machines and fifty-nine exercises, with no id used twice.

    A duplicate id would quietly merge two exercises' histories.
    """
    assert len(MACHINES) == 8
    assert len(MACHINE_EXERCISES) == 59
    ids = [d["id"] for d in MACHINE_EXERCISE_DOCS]
    assert len(set(ids)) == len(ids)


def test_every_exercise_belongs_to_a_machine_that_exists():
    known = {m["id"] for m in MACHINES}
    for d in MACHINE_EXERCISE_DOCS:
        assert d["machine_id"] in known, d["id"]
        assert d["machine_name"], d["id"]
        # Every machine says how its load should be read, so a member's history
        # never adds a Smith bar to a cable stack.
        assert d["load_convention"], d["id"]


def test_a_gated_exercise_says_what_needs_checking():
    """"Conditional" with no reason is something nobody can action."""
    for d in MACHINE_EXERCISE_DOCS:
        if d["needs_check"]:
            assert len(d["needs_check"]) > 20, d["id"]
            assert d["verified"] is False, d["id"]
        else:
            assert d["verified"] is True, d["id"]


def test_most_of_the_library_is_usable_without_a_check():
    """A gate that hides most of the library is a gate nobody will respect.

    Ordinary machine work - a leg press, a pulldown on the bar it came with -
    needs no confirmation. Only genuinely conditional setups do.
    """
    gated = [d for d in MACHINE_EXERCISE_DOCS if d["needs_check"]]
    assert len(gated) < len(MACHINE_EXERCISE_DOCS) / 2


# ---- what a member is offered --------------------------------------------
def test_member_gets_the_library_with_its_detail(s, member_auth):
    body = _member_ids(s, member_auth)
    assert len(body["machines"]) == 8
    by_id = {e["id"]: e for e in body["exercises"]}

    press = by_id["ex_lp01"]
    assert press["machine_name"] == "Nautilus Impact seated leg press"
    assert press["muscles"] == ["Quadriceps", "Glutes"]
    assert press["default_reps"] == "10-15"
    assert press["rest_sec"] == 120
    assert "foot" in press["setup"].lower()
    assert press["avoid"]


def test_the_clubs_own_exercises_are_still_there(s, member_auth):
    """One library, so a lift in someone's own program shares its history with
    the same lift on a board."""
    body = _member_ids(s, member_auth)
    cats = {e.get("category") for e in body["exercises"]}
    assert "machine" in cats
    assert cats & {"upper", "lower"}, cats


def test_unconfirmed_exercises_are_not_offered(s, member_auth):
    body = _member_ids(s, member_auth)
    offered = {e["id"] for e in body["exercises"]}
    for eid in GATED:
        assert eid not in offered, f"{eid} was offered before anyone checked the equipment"


def test_machines_report_which_exercises_are_on_them(s, member_auth):
    body = _member_ids(s, member_auth)
    offered = {e["id"] for e in body["exercises"]}
    for m in body["machines"]:
        assert m["setup"] and m["confirm"]
        # A machine only lists exercises the member can actually pick.
        for eid in m["exercise_ids"]:
            assert eid in offered


# ---- the coach's view ----------------------------------------------------
def test_a_member_cannot_see_the_coach_view(s, member_auth):
    r = s.get(f"{s.api}/coach/machines", headers=member_auth["headers"], timeout=30)
    assert r.status_code == 403


def test_coach_sees_everything_including_what_needs_checking(s, admin_auth):
    r = s.get(f"{s.api}/coach/machines", headers=admin_auth["headers"], timeout=30)
    assert r.status_code == 200, r.text
    machines = r.json()["machines"]
    assert sum(len(m["exercises"]) for m in machines) == 59
    assert sum(m["awaiting_check"] for m in machines) > 0
    gated = [e for m in machines for e in m["exercises"] if e["id"] in GATED]
    assert len(gated) == len(GATED)
    for e in gated:
        assert e["needs_check"], e["id"]


def test_a_coach_can_let_an_exercise_in_and_take_it_back_out(s, admin_auth, member_auth):
    """Withdrawing matters as much as confirming: an attachment that has gone
    missing should take its exercises out of the picker again."""
    eid = "ex_lp04"
    url = f"{s.api}/coach/machines/exercise/{eid}/verify"

    assert s.post(url, json={"verified": True}, headers=admin_auth["headers"], timeout=30).status_code == 200
    assert eid in {e["id"] for e in _member_ids(s, member_auth)["exercises"]}

    assert s.post(url, json={"verified": False}, headers=admin_auth["headers"], timeout=30).status_code == 200
    assert eid not in {e["id"] for e in _member_ids(s, member_auth)["exercises"]}


def test_verifying_something_that_is_not_a_machine_exercise_is_a_404(s, admin_auth):
    r = s.post(f"{s.api}/coach/machines/exercise/ex_nope/verify",
               json={"verified": True}, headers=admin_auth["headers"], timeout=30)
    assert r.status_code == 404


def test_a_member_cannot_confirm_their_own_equipment(s, member_auth):
    r = s.post(f"{s.api}/coach/machines/exercise/ex_lp04/verify",
               json={"verified": True}, headers=member_auth["headers"], timeout=30)
    assert r.status_code == 403


# ---- a photo of the machine ----------------------------------------------
# A name does not tell a member which rig on the floor to walk to. One photo per
# machine does, so a coach takes it and every member reads it.
GOOD = "https://res.cloudinary.com/demo/image/upload/v1/hyperfit/machines/x.jpg"


def test_a_member_cannot_set_a_machine_photo(s, member_auth):
    """Every member sees it, so only staff may put one there."""
    r = s.post(f"{s.api}/coach/machines/M05/photo", json={"photo_url": GOOD},
               headers=member_auth["headers"], timeout=30)
    assert r.status_code == 403
    r = s.delete(f"{s.api}/coach/machines/M05/photo",
                 headers=member_auth["headers"], timeout=30)
    assert r.status_code == 403


def test_a_member_cannot_sign_a_machine_upload(s, member_auth):
    r = s.post(f"{s.api}/media/sign", json={"kind": "machine"},
               headers=member_auth["headers"], timeout=30)
    assert r.status_code == 403


def test_only_our_own_image_links_are_stored(s, admin_auth):
    """A client handing back any URL at all would have the app render it."""
    for bad in ("https://evil.example.com/a.jpg",
                "javascript:alert(1)",
                "http://res.cloudinary.com/demo/image/upload/a.jpg",   # not https
                ""):
        r = s.post(f"{s.api}/coach/machines/M05/photo", json={"photo_url": bad},
                   headers=admin_auth["headers"], timeout=30)
        assert r.status_code == 400, f"{bad!r} was accepted"


# ---- one movement per choice ---------------------------------------------
# db.exercises holds a row per pod on every board. That is right for the boards
# and wrong for a picker: a member was offered "Bicycle Abs + Russian Twists" as
# a single choice and could pick neither movement alone, plus "Back Squat" three
# times and a "Core Finisher" that is a slot on a sheet, not an exercise.
import re as _re

_PAIR = _re.compile(r"\s[+&]\s|\(superset\)|\bsuperset\b", _re.I)


def test_no_choice_contains_two_movements(s, member_auth):
    offered = [e["name"] for e in _member_ids(s, member_auth)["exercises"]]
    paired = [n for n in offered if _PAIR.search(n)]
    assert not paired, f"these offer more than one exercise in one choice: {paired}"


def test_placeholders_are_not_offered(s, member_auth):
    """"Core Finisher" is a slot on a board. Nobody can log it."""
    offered = {(e["name"] or "").strip().lower() for e in _member_ids(s, member_auth)["exercises"]}
    assert not offered & {"core", "core finisher", "finisher"}


def test_each_movement_appears_once(s, member_auth):
    """The same lift on three boards is three rows and one exercise.

    Six indistinguishable rows is worse than one, and which one a member picks
    decides where their history lands.
    """
    offered = [e["name"] for e in _member_ids(s, member_auth)["exercises"]]
    seen = {}
    for n in offered:
        seen.setdefault(n.lower(), []).append(n)
    repeated = {k: v for k, v in seen.items() if len(v) > 1}
    assert not repeated, f"offered more than once: {repeated}"


def test_a_plural_and_its_singular_are_one_movement(s, member_auth):
    """"Standing Calf Raise" and "Standing Calf Raises" are the same lift."""
    from server import _canonical
    offered = [e["name"] for e in _member_ids(s, member_auth)["exercises"]]
    keys = {}
    for n in offered:
        keys.setdefault(_canonical(n), []).append(n)
    folded = {k: v for k, v in keys.items() if len(v) > 1}
    assert not folded, f"the same movement under two spellings: {folded}"


def test_the_movements_inside_a_pair_can_be_chosen_alone(s, member_auth):
    """The point of the change: each half of a board couplet is pickable."""
    offered = {(e["name"] or "").lower() for e in _member_ids(s, member_auth)["exercises"]}
    for name in ("bicycle abs", "russian twists", "sled push", "sled pull",
                 "crunches", "windscreen wipers", "lateral raise", "front raise",
                 "goblet squat", "thrusters", "band jumps", "band rows"):
        assert name in offered, f"{name} cannot be chosen on its own"


def test_a_picked_movement_carries_its_own_coaching(s, member_auth):
    """A row with no setup note tells a member nothing about what to do."""
    by_name = {(e["name"] or "").lower(): e
               for e in _member_ids(s, member_auth)["exercises"]}
    for name in ("sled push", "russian twists", "goblet squat"):
        e = by_name[name]
        assert e["setup"] and e["avoid"] and e["muscles"], name
        assert e["default_sets"] and e["default_reps"], name


def test_every_machine_exercise_is_offered(s, member_auth):
    """The filtering must never cost the floor an exercise.

    De-duplicating by name is the risk: a board pod sharing a name with a
    machine exercise could win and take the machine's own entry - with its
    setup, its load convention, its rest - out of the list.
    """
    from machines import MACHINE_EXERCISE_DOCS
    body = _member_ids(s, member_auth)
    ids = {e["id"] for e in body["exercises"]}
    # Only the ones a coach has confirmed can be expected here.
    expected = [m for m in MACHINE_EXERCISE_DOCS if not m["needs_check"]]
    missing = [m["name"] for m in expected if m["id"] not in ids]
    assert not missing, f"the picker lost these machine exercises: {missing}"


def test_each_machine_still_lists_all_of_its_own_exercises(s, member_auth):
    body = _member_ids(s, member_auth)
    offered = {e["id"] for e in body["exercises"]}
    for m in body["machines"]:
        assert m["exercise_ids"], f"{m['name']} offers nothing"
        for eid in m["exercise_ids"]:
            assert eid in offered, f"{m['name']} lists {eid} but it is not offered"


def test_two_names_for_one_exercise_are_folded(s, member_auth):
    """The gym has one leg press and one pulldown station, not two of each."""
    from server import _canonical, _SAME_EXERCISE_NAMES
    for a, b in _SAME_EXERCISE_NAMES:
        assert _canonical(a) == _canonical(b), f"{a} and {b} did not fold"
    # Exactly one of each pair is offered, never both. Which one survives
    # depends on the floor: the richer entry wins, but a machine exercise still
    # waiting on an attachment is not offered at all, and then the board's own
    # name is the only one left. Both are correct, so the invariant is "one".
    offered = {(e["name"] or "").lower() for e in _member_ids(s, member_auth)["exercises"]}
    for a, b in _SAME_EXERCISE_NAMES:
        both = {a.lower(), b.lower()} & offered
        assert len(both) <= 1, f"{a} and {b} are both offered: {both}"


def test_different_lifts_that_share_words_stay_separate(s, member_auth):
    """A free bar and a fixed rail are not the same lift, and the club runs both."""
    from server import _canonical
    for a, b in [("Barbell Bench Press", "Smith flat bench press"),
                 ("Barbell Hip Thrust", "Smith hip thrust"),
                 ("Back Squat", "Smith squat"),
                 ("Seated leg press", "Single leg press"),
                 ("Seated leg press", "Paused seated leg press"),
                 ("Lying Hamstring Curl", "Seated leg curl")]:
        assert _canonical(a) != _canonical(b), f"{a} was wrongly merged with {b}"
