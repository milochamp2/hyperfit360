"""The trainer's assistant, and the programs a coach hands over.

The parsing tests matter most. Everything else here is a guard; `parse_program`
is where a plausible-looking answer from Claude turns into rows a member will
open on the gym floor, and it is the one piece that has to cope with an answer
nobody wrote by hand - a stray code fence, a rep count that came back as a
number, an exercise we have never owned.

The suite talks to a running server and cannot stub out a call to Anthropic, so
the parser is tested directly and the routes are tested for the things that do
not need a real answer: who is allowed in, and what happens when the key is not
set.
"""
import pytest

import assistant

LIB = {
    "seated leg press": {"id": "ex_lp01", "name": "Seated leg press"},
    "overhand lat pulldown": {"id": "ex_ld01", "name": "Overhand lat pulldown"},
    "seated leg curl": {"id": "ex_lc01", "name": "Seated leg curl"},
}


def draft(pods, **extra):
    import json
    return json.dumps({"title": "T", "rationale": "R", "pods": pods, **extra})


# ---- parsing what Claude sends back --------------------------------------
def test_a_clean_draft_becomes_pods():
    out = assistant.parse_program(
        draft([{"exercise_name": "Seated leg press", "sets": 3, "reps": "8-12"}]), LIB, 12)
    assert out["title"] == "T"
    assert out["pods"] == [{"exercise_id": "ex_lp01", "exercise_name": "Seated leg press",
                            "sets": 3, "reps": "8-12", "notes": None}]
    assert out["dropped"] == []


def test_a_fenced_answer_is_still_a_draft():
    """Bare JSON is asked for; a fence arrives anyway often enough to handle."""
    body = draft([{"exercise_name": "Seated leg press", "sets": 2, "reps": "10-15"}])
    for raw in (f"```json\n{body}\n```", f"```\n{body}\n```", f"```JSON\n{body}\n```  "):
        assert len(assistant.parse_program(raw, LIB, 12)["pods"]) == 1


def test_the_library_spelling_wins():
    """"Seated Leg Press" has to find "Seated leg press", or the pod cannot log."""
    out = assistant.parse_program(
        draft([{"exercise_name": "  SEATED LEG PRESS  ", "sets": 3, "reps": "10"}]), LIB, 12)
    assert out["pods"][0]["exercise_name"] == "Seated leg press"
    assert out["pods"][0]["exercise_id"] == "ex_lp01"


def test_an_exercise_we_do_not_have_is_reported_not_hidden():
    """A coach must be able to see the draft is not what they asked for."""
    out = assistant.parse_program(draft([
        {"exercise_name": "Seated leg press", "sets": 3, "reps": "10"},
        {"exercise_name": "Hack Squat 3000", "sets": 3, "reps": "10"},
    ]), LIB, 12)
    assert len(out["pods"]) == 1
    assert out["dropped"] == ["Hack Squat 3000"]


def test_reps_are_always_a_string():
    """A model asked for "8-12" sometimes answers 10, and a pod stores a range."""
    out = assistant.parse_program(
        draft([{"exercise_name": "Seated leg press", "sets": 3, "reps": 10}]), LIB, 12)
    assert out["pods"][0]["reps"] == "10"


def test_sets_are_clamped_and_survive_nonsense():
    cases = [("4", 4), (99, 10), (0, 3), (-5, 1), (None, 3), ("many", 3), (2.9, 2)]
    for given, want in cases:
        out = assistant.parse_program(
            draft([{"exercise_name": "Seated leg curl", "sets": given, "reps": "10"}]), LIB, 12)
        assert out["pods"][0]["sets"] == want, f"sets={given!r}"


def test_more_pods_than_allowed_are_cut():
    pods = [{"exercise_name": "Seated leg press", "sets": 3, "reps": "10"}] * 20
    assert len(assistant.parse_program(draft(pods), LIB, 5)["pods"]) == 5


def test_notes_are_trimmed_and_optional():
    out = assistant.parse_program(draft([
        {"exercise_name": "Seated leg press", "sets": 3, "reps": "10", "notes": "  go slow  "},
        {"exercise_name": "Seated leg curl", "sets": 3, "reps": "10", "notes": "   "},
    ]), LIB, 12)
    assert out["pods"][0]["notes"] == "go slow"
    assert out["pods"][1]["notes"] is None


@pytest.mark.parametrize("raw", [
    "", "   ", "I'd be happy to help! Here is a program:",
    "[1, 2, 3]", '"a string"', "{}", '{"pods": []}', '{"pods": "lots"}',
    '{"title": "T"}', "```json\nnot json\n```",
])
def test_an_unusable_answer_raises_something_a_coach_can_read(raw):
    with pytest.raises(assistant.DraftError) as e:
        assistant.parse_program(raw, LIB, 12)
    assert "Try asking again" in str(e.value)


def test_a_draft_of_only_unknown_exercises_is_refused():
    """Returning an empty program would look like it worked."""
    with pytest.raises(assistant.DraftError):
        assistant.parse_program(draft([{"exercise_name": "Nope", "sets": 3, "reps": "10"}]), LIB, 12)


# ---- the brief ------------------------------------------------------------
def test_the_brief_describes_this_gym():
    p = assistant.system_prompt()
    for expected in ("HYPERFIT360", "Mitcham", "Nautilus Impact seated leg press",
                     "Youth Program" if "Youth Program" in p else "youth",
                     "dietitian", "physio"):
        assert expected.lower() in p.lower(), expected


def test_the_brief_is_for_staff_not_members():
    p = assistant.system_prompt().lower()
    assert "never a member directly" in p


def test_the_brief_reports_the_floor_it_is_given():
    """A coach who confirms an attachment should stop being warned about it."""
    flag = "NEEDS AN EQUIPMENT CHECK"
    nothing_pending = assistant.system_prompt(set()).count(flag)
    one_pending = assistant.system_prompt({"ex_lp04"}).count(flag)
    from_the_file = assistant.system_prompt().count(flag)
    assert one_pending == nothing_pending + 1
    assert from_the_file > one_pending


def test_trim_starts_on_a_user_message():
    """The Messages API rejects a conversation that opens with the assistant."""
    history = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}] * 40
    kept = assistant.trim(history)
    assert kept and kept[0]["role"] == "user"
    assert len(kept) <= assistant.HISTORY_TURNS
    assert all(set(m) == {"role", "content"} for m in kept), "timestamps should not be sent"


def test_trim_of_nothing_is_nothing():
    assert assistant.trim([]) == []


# ---- who is allowed in ---------------------------------------------------
@pytest.fixture(autouse=True)
def _api_on_session(s, api):
    s.api = api


def test_a_member_cannot_reach_the_assistant(s, member_auth):
    h = member_auth["headers"]
    assert s.get(f"{s.api}/coach/assistant", headers=h, timeout=30).status_code == 403
    assert s.post(f"{s.api}/coach/assistant", json={"message": "hi"},
                  headers=h, timeout=30).status_code == 403
    assert s.delete(f"{s.api}/coach/assistant", headers=h, timeout=30).status_code == 403
    assert s.post(f"{s.api}/coach/assistant/program", json={"brief": "a leg day"},
                  headers=h, timeout=30).status_code == 403


def test_a_member_cannot_assign_a_program_to_anyone(s, member_auth):
    r = s.post(f"{s.api}/coach/programs/for/u_member",
               json={"title": "Mine", "pods": [{"exercise_id": "ex_lp01",
                                                "exercise_name": "Seated leg press",
                                                "sets": 3, "reps": "10"}]},
               headers=member_auth["headers"], timeout=30)
    assert r.status_code == 403


def test_a_coach_gets_a_thread_and_can_clear_it(s, admin_auth):
    h = admin_auth["headers"]
    r = s.get(f"{s.api}/coach/assistant", headers=h, timeout=30)
    assert r.status_code == 200, r.text
    body = r.json()
    assert isinstance(body["messages"], list)
    assert isinstance(body["configured"], bool)
    assert s.delete(f"{s.api}/coach/assistant", headers=h, timeout=30).status_code == 200
    assert s.get(f"{s.api}/coach/assistant", headers=h, timeout=30).json()["messages"] == []


def test_an_empty_question_is_rejected(s, admin_auth):
    r = s.post(f"{s.api}/coach/assistant", json={"message": ""},
               headers=admin_auth["headers"], timeout=30)
    assert r.status_code == 422


def test_without_a_key_the_assistant_says_so_rather_than_crashing(s, admin_auth):
    """Degrading honestly matters: a 503 can be explained on screen, a 500 cannot."""
    h = admin_auth["headers"]
    if s.get(f"{s.api}/coach/assistant", headers=h, timeout=30).json()["configured"]:
        pytest.skip("this server has an Anthropic key, so there is nothing to degrade")
    r = s.post(f"{s.api}/coach/assistant", json={"message": "what are our hours?"},
               headers=h, timeout=60)
    assert r.status_code == 503
    assert "not set up" in r.json()["detail"].lower()


# ---- handing a program to a member --------------------------------------
def test_a_coach_can_give_a_member_a_program_and_the_member_trains_it(s, admin_auth, member_auth):
    """It is stored as the member's own programs are, so it trains unchanged."""
    pods = [{"exercise_id": "ex_lp01", "exercise_name": "Seated leg press", "sets": 3, "reps": "10-15"},
            {"exercise_id": "ex_ld01", "exercise_name": "Overhand lat pulldown", "sets": 3, "reps": "8-12"}]
    member_id = member_auth["user"]["id"]

    r = s.post(f"{s.api}/coach/programs/for/{member_id}",
               json={"title": "Return to training", "pods": pods,
                     "note": "Start light, we will review on Friday."},
               headers=admin_auth["headers"], timeout=30)
    assert r.status_code == 200, r.text
    pid = r.json()["program"]["id"]

    try:
        mine = s.get(f"{s.api}/member/programs/mine", headers=member_auth["headers"],
                     timeout=30).json()["programs"]
        assert pid in {p["id"] for p in mine}

        # And it opens as a trainable session, with the coach's note on it.
        sess = s.get(f"{s.api}/member/session/{pid}", headers=member_auth["headers"], timeout=30)
        assert sess.status_code == 200, sess.text
        body = sess.json()["session"]
        assert len(body["pods"]) == 2
        assert "Friday" in " ".join(body.get("instructions") or [])
        assert body["written_by_name"], "a member should see this came from a coach"
    finally:
        s.delete(f"{s.api}/member/programs/mine/{pid}",
                 headers=member_auth["headers"], timeout=30)


def test_assigning_to_someone_who_does_not_exist_is_a_404(s, admin_auth):
    r = s.post(f"{s.api}/coach/programs/for/u_nobody",
               json={"title": "X", "pods": [{"exercise_id": "ex_lp01",
                                             "exercise_name": "Seated leg press",
                                             "sets": 3, "reps": "10"}]},
               headers=admin_auth["headers"], timeout=30)
    assert r.status_code == 404
