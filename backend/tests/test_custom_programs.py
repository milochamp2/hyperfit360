"""A member's own programs.

Everything else in the app is a sheet the club wrote. These are stored as
ordinary sessions with an owner, so the training screen works on them
unchanged - which is the whole point, and also the risk: a session id is now
sometimes private, and the endpoint that serves sessions has to know that.
"""
import sys
import uuid
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import content  # noqa: E402

TIMEOUT = 30


def _wall_upper() -> str:
    """The Upper Body sheet on the wall today - templates follow the rotation."""
    return next(s for s in content.STRENGTH_BLOCKS[content.ACTIVE_STRENGTH_BLOCK] if "upper" in s)


def _new_member(api, name="Builder"):
    email = f"custom_{uuid.uuid4().hex[:10]}@example.com"
    r = requests.post(f"{api}/auth/register",
                      json={"name": name, "email": email, "password": "FirstPass1!"},
                      timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}, "email": email}


def _save(api, m, title, pods, pid=None):
    body = {"title": title, "pods": pods}
    if pid:
        body["id"] = pid
    return requests.post(f"{api}/member/programs/mine", json=body, headers=m["headers"], timeout=TIMEOUT)


def _pod(ex_id="ex_p3_ohp", name="Overhead Press", sets=3, reps="10"):
    return {"exercise_id": ex_id, "exercise_name": name, "sets": sets, "reps": reps}


class TestTheLibrary:
    def test_a_member_can_read_it(self, api, member_auth):
        r = requests.get(f"{api}/member/exercises", headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        ex = r.json()["exercises"]
        assert len(ex) > 20, "the club's own sheets should already have filled this"
        assert all("id" in e and "name" in e for e in ex)

    def test_it_is_sorted_so_the_picker_is_usable(self, api, member_auth):
        names = [e["name"].lower() for e in
                 requests.get(f"{api}/member/exercises", headers=member_auth["headers"],
                              timeout=TIMEOUT).json()["exercises"]]
        assert names == sorted(names)

    def test_a_member_can_add_one_the_club_has_not_got(self, api):
        m = _new_member(api)
        name = f"Test Machine {uuid.uuid4().hex[:6]}"
        r = requests.post(f"{api}/member/exercises", json={"name": name},
                          headers=m["headers"], timeout=TIMEOUT)
        assert r.status_code == 200, r.text
        assert r.json()["created"] is True
        assert r.json()["exercise"]["name"] == name

    def test_adding_one_that_exists_returns_the_existing_one(self, api):
        """Two "Leg Press" entries would split one member's history in two."""
        m = _new_member(api)
        first = requests.post(f"{api}/member/exercises", json={"name": "Standing Calf Raises"},
                              headers=m["headers"], timeout=TIMEOUT).json()
        assert first["created"] is False
        again = requests.post(f"{api}/member/exercises", json={"name": "standing CALF raises"},
                              headers=m["headers"], timeout=TIMEOUT).json()
        assert again["created"] is False
        assert again["exercise"]["id"] == first["exercise"]["id"]

    def test_a_one_letter_name_is_refused(self, api):
        m = _new_member(api)
        r = requests.post(f"{api}/member/exercises", json={"name": "x"},
                          headers=m["headers"], timeout=TIMEOUT)
        assert r.status_code == 422


class TestBuildingOne:
    def test_a_program_is_saved_and_listed(self, api):
        m = _new_member(api)
        r = _save(api, m, "Push Day", [_pod(), _pod("ex_p1_bench", "Barbell Bench Press", 4, "6-8")])
        assert r.status_code == 200, r.text

        listed = requests.get(f"{api}/member/programs/mine", headers=m["headers"],
                              timeout=TIMEOUT).json()["programs"]
        assert len(listed) == 1
        assert listed[0]["title"] == "Push Day" and listed[0]["pods"] == 2
        assert listed[0]["exercises"] == ["Overhead Press", "Barbell Bench Press"]

    def test_it_opens_in_the_ordinary_training_screen(self, api):
        """The point of storing it as a session: no special case to train it."""
        m = _new_member(api)
        pid = _save(api, m, "Push Day", [_pod(sets=4, reps="8")]).json()["program"]["id"]

        d = requests.get(f"{api}/member/session/{pid}?week=1", headers=m["headers"],
                         timeout=TIMEOUT).json()["session"]
        assert d["title"] == "Push Day"
        assert d["pods"][0]["track"] == "sets" and d["pods"][0]["sets"] == 4
        assert d["pods"][0]["reps"] == "8"
        assert "previous" in d["pods"][0]

    def test_what_is_logged_against_it_comes_back(self, api):
        m = _new_member(api)
        pid = _save(api, m, "Push Day", [_pod()]).json()["program"]["id"]
        body = {"session_id": pid, "session_title": "Push Day", "week": 1, "day": "flex",
                "entries": [{"exercise_id": "ex_p3_ohp", "exercise_name": "Overhead Press",
                             "completed": True, "pain_flag": False,
                             "sets": [{"load": 40, "reps": 10, "rpe": None, "machine": None}]}]}
        assert requests.post(f"{api}/member/workout-log", json=body,
                             headers=m["headers"], timeout=TIMEOUT).status_code == 200

        log = requests.get(f"{api}/member/session/{pid}?week=1", headers=m["headers"],
                           timeout=TIMEOUT).json()["existing_log"]
        assert log["entries"][0]["sets"][0]["load"] == 40

    def test_editing_replaces_rather_than_duplicates(self, api):
        m = _new_member(api)
        pid = _save(api, m, "Push Day", [_pod()]).json()["program"]["id"]
        r = _save(api, m, "Push Day v2", [_pod(), _pod("ex_p1_bench", "Bench")], pid=pid)
        assert r.status_code == 200, r.text

        listed = requests.get(f"{api}/member/programs/mine", headers=m["headers"],
                              timeout=TIMEOUT).json()["programs"]
        assert len(listed) == 1 and listed[0]["title"] == "Push Day v2" and listed[0]["pods"] == 2

    def test_a_program_with_no_exercises_is_refused(self, api):
        m = _new_member(api)
        assert _save(api, m, "Empty", []).status_code == 422

    def test_deleting_keeps_the_training_that_happened(self, api):
        """Deleting a plan is not the same as saying the sessions never happened."""
        m = _new_member(api)
        pid = _save(api, m, "Push Day", [_pod()]).json()["program"]["id"]
        requests.post(f"{api}/member/workout-log",
                      json={"session_id": pid, "session_title": "Push Day", "week": 1, "day": "flex",
                            "entries": [{"exercise_id": "ex_p3_ohp", "exercise_name": "Overhead Press",
                                         "completed": True, "pain_flag": False,
                                         "sets": [{"load": 40, "reps": 10, "rpe": None, "machine": None}]}]},
                      headers=m["headers"], timeout=TIMEOUT)

        assert requests.delete(f"{api}/member/programs/mine/{pid}",
                               headers=m["headers"], timeout=TIMEOUT).status_code == 200
        assert requests.get(f"{api}/member/programs/mine", headers=m["headers"],
                            timeout=TIMEOUT).json()["programs"] == []

        prog = requests.get(f"{api}/member/progress", headers=m["headers"], timeout=TIMEOUT).json()
        assert prog["summary"]["sessions"] == 1, "the logged session should survive the plan"


class TestStartingFromAClubProgram:
    def test_the_club_s_sheets_are_offered(self, api, member_auth):
        d = requests.get(f"{api}/member/programs/templates", headers=member_auth["headers"],
                         timeout=TIMEOUT).json()["templates"]
        assert d, "a member should be able to start from one of the club's own sheets"
        names = {t["title"] for t in d}
        assert any("Upper Body" in n for n in names), names
        assert all(t["pods"] for t in d), "a template with nothing to copy is not a template"

    def test_a_template_carries_the_sheet_s_own_numbers(self, api, member_auth):
        d = requests.get(f"{api}/member/programs/templates", headers=member_auth["headers"],
                         timeout=TIMEOUT).json()["templates"]
        upper = next(t for t in d if t["id"] == _wall_upper())
        assert upper["pods"][0]["sets"] == 3, "the strength sheets run three working sets"
        assert all(p["exercise_id"] and p["exercise_name"] for p in upper["pods"])

    def test_the_core_finisher_is_left_out(self, api, member_auth):
        """It is counted in seconds, which the builder cannot represent."""
        d = requests.get(f"{api}/member/programs/templates", headers=member_auth["headers"],
                         timeout=TIMEOUT).json()["templates"]
        upper = next(t for t in d if t["id"] == _wall_upper())
        assert not any("core" in p["exercise_name"].lower() for p in upper["pods"])

    def test_hybrid_is_not_offered_as_a_template(self, api, member_auth):
        """Its pods are counted in rounds, not sets and reps."""
        d = requests.get(f"{api}/member/programs/templates", headers=member_auth["headers"],
                         timeout=TIMEOUT).json()["templates"]
        assert not any(t["id"].startswith("sess_hybrid") for t in d)

    def test_a_copy_is_a_copy(self, api):
        """Editing what was copied must not touch the club's own sheet."""
        m = _new_member(api)
        t = next(x for x in requests.get(f"{api}/member/programs/templates", headers=m["headers"],
                                         timeout=TIMEOUT).json()["templates"] if x["id"] == _wall_upper())
        pods = [dict(p, sets=9) for p in t["pods"]]
        assert _save(api, m, "My Upper", pods).status_code == 200

        club = requests.get(f"{api}/member/session/{_wall_upper()}?week=1", headers=m["headers"],
                            timeout=TIMEOUT).json()["session"]
        working = [p for p in club["pods"] if not p.get("finisher")]
        assert all(p["sets"] == 3 for p in working), "the club's sheet was edited"

    def test_a_stranger_cannot_read_them(self, api):
        assert requests.get(f"{api}/member/programs/templates", timeout=TIMEOUT).status_code == 401


class TestItIsPrivate:
    def test_another_member_cannot_open_it(self, api):
        """A session id used to be public. Now some of them are not."""
        mine = _new_member(api, "Owner")
        theirs = _new_member(api, "Stranger")
        pid = _save(api, mine, "Push Day", [_pod()]).json()["program"]["id"]

        r = requests.get(f"{api}/member/session/{pid}?week=1", headers=theirs["headers"], timeout=TIMEOUT)
        assert r.status_code == 404, "somebody else's program must not be readable"

    def test_another_member_cannot_edit_or_delete_it(self, api):
        mine = _new_member(api, "Owner")
        theirs = _new_member(api, "Stranger")
        pid = _save(api, mine, "Push Day", [_pod()]).json()["program"]["id"]

        assert _save(api, theirs, "Hijacked", [_pod()], pid=pid).status_code == 404
        assert requests.delete(f"{api}/member/programs/mine/{pid}",
                               headers=theirs["headers"], timeout=TIMEOUT).status_code == 404
        # And the owner's copy is untouched.
        assert requests.get(f"{api}/member/programs/mine", headers=mine["headers"],
                            timeout=TIMEOUT).json()["programs"][0]["title"] == "Push Day"

    def test_it_does_not_appear_in_anyone_else_s_list(self, api):
        mine = _new_member(api, "Owner")
        theirs = _new_member(api, "Stranger")
        _save(api, mine, "Push Day", [_pod()])
        assert requests.get(f"{api}/member/programs/mine", headers=theirs["headers"],
                            timeout=TIMEOUT).json()["programs"] == []

    def test_the_club_s_own_sessions_are_still_open_to_everyone(self, api, member_auth):
        """Only owned sessions are private; a board is a board."""
        r = requests.get(f"{api}/member/session/{_wall_upper()}?week=1",
                         headers=member_auth["headers"], timeout=TIMEOUT)
        assert r.status_code == 200

    def test_a_stranger_cannot_reach_any_of_it(self, api):
        assert requests.get(f"{api}/member/programs/mine", timeout=TIMEOUT).status_code == 401
        assert requests.get(f"{api}/member/exercises", timeout=TIMEOUT).status_code == 401


class TestOnTheProgramsTab:
    def test_it_is_offered_as_a_pathway(self, api, member_auth):
        d = requests.get(f"{api}/member/classes", headers=member_auth["headers"], timeout=TIMEOUT).json()
        mine = next((p for p in d["pathways"] if p["key"] == "mine"), None)
        assert mine, "a member needs a way in"
        assert mine["route"] == "/(member)/my-programs"
