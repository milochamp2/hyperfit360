"""The trainer's assistant: Claude, briefed on this gym.

A personal trainer standing on the floor has questions a general chatbot
answers badly - "what can I superset with the leg press on our Nautilus",
"rewrite week 4 of the youth block for a kid who cannot hinge yet", "what are
our Recovery Hub hours". All three need to know *this* club: our machines, our
boards, our youth program, our opening hours. So the brief is built from the
same content the app serves, not written out again here, and a change to the
club's hours or its active strength block reaches the assistant on the next
request.

**Staff only.** Every route that uses this checks for a coach or an admin.
That is a deliberate line, not an oversight: the member-facing chatbot is a
separate, later piece of work, and the statement given to App Review says no
member interacts with an AI feature directly. A trainer using Claude to draft a
program is the same kind of tool as the reply suggestions on a check-in.

What it will not do:

* Diagnose, or work around pain. "Their knee hurts on the leg press" is a
  referral, not a programming problem, and the assistant says so.
* Prescribe clinical nutrition. It can talk about the club's own nutrition
  material and ordinary sports nutrition; a medical condition goes to a
  dietitian.
* Invent exercises. Program drafts are validated against the real library
  afterwards, because an exercise the app has never heard of cannot be logged.
* Treat a 15-year-old as a small adult. Youth athletes get the conservative
  answer, and the assistant is told to say when something needs the coach's own
  eyes on the kid.
"""
import json
import logging
import re

import ai
from content import (
    GYM_INFO, class_types, CLASS_SESSION_DEFS,
    NUTRITION_SECTIONS, NUTRITION_GOALS, DAILY_HABITS, NUTRITION_DISCLAIMER,
    STRENGTH_BLOCKS, active_strength_block, active_strength_week, active_strength_weeks,
    youth_week, RECOVERY_MODALITIES, HYROX_STATIONS,
)
from machines import MACHINES, MACHINE_EXERCISES

logger = logging.getLogger("hyperfit.assistant")

# How much of the conversation travels with each question. A trainer working
# through a program refers back several turns; beyond that the cost grows for
# nothing, and the thread is on screen anyway.
HISTORY_TURNS = 16

# A question, and its answer, are both bounded. The cap on the question is
# generous enough to paste a member's history into.
MAX_QUESTION = 4000
MAX_ANSWER_TOKENS = 2000


def _machine_library(pending: set[str] | None = None) -> str:
    """Every machine and what can be done on it, compactly.

    Program design needs the name, the muscles and the prescription. The setup
    and the what-to-avoid notes are long, and the app already shows them on the
    exercise itself, so they stay out of the brief.

    `pending` is the exercise ids still waiting on an equipment check, read from
    the database by the caller. Passing it means a coach who confirms an
    attachment stops being warned about it; leaving it out falls back to the
    library's own flags, which is the cautious direction to be wrong in.
    """
    by_machine: dict[str, list[str]] = {}
    for ex in MACHINE_EXERCISES:
        bits = [ex["name"], " / ".join(ex["muscles"]),
                f"{ex['sets']}x{ex['reps']}" + (" each side" if ex["per_side"] else "")]
        if ex["level"] != "beginner":
            bits.append(ex["level"])
        waiting = (f"ex_{ex['id'].lower()}" in pending) if pending is not None \
            else bool(ex["needs_check"])
        if waiting:
            bits.append("NEEDS AN EQUIPMENT CHECK before anyone is given it")
        by_machine.setdefault(ex["machine_id"], []).append("    - " + "; ".join(bits))

    out = []
    for m in MACHINES:
        out.append(f"  {m['name']} ({', '.join(m['uses'])})")
        out.extend(by_machine.get(m["id"], []))
    return "\n".join(out)


def _club_sessions() -> str:
    """The boards as they stand, so a draft fits what the club already runs."""
    out = []
    for cls in class_types():
        sessions = cls.get("sessions") or []
        head = f"  {cls['title']}"
        if cls.get("blurb"):
            head += f" - {cls['blurb']}"
        out.append(head)
        for sid in sessions:
            d = CLASS_SESSION_DEFS.get(sid)
            if not d:
                continue
            title, focus, _cat, pods = d
            names = ", ".join(p[1] for p in pods[:10])
            out.append(f"    {title} ({focus}): {names}")
    return "\n".join(out)


def _youth() -> str:
    lines = []
    for day in youth_week():
        if day["rest"]:
            lines.append(f"  {day['day'].title()}: rest - {day['summary']}")
        else:
            note = "" if day["has_exercises"] else "  [the coaches are still writing this one]"
            lines.append(f"  {day['day'].title()}: {day['title']} - {day['summary']}"
                         f" ({day['duration_label']}){note}")
    return "\n".join(lines)


def _nutrition() -> str:
    goals = ", ".join(g["name"] for g in NUTRITION_GOALS)
    habits = ", ".join(h["label"] for h in DAILY_HABITS)
    topics = ", ".join(s["title"] for s in NUTRITION_SECTIONS)
    return (f"  Goals the app offers: {goals}\n"
            f"  Daily habits it tracks: {habits}\n"
            f"  Written guidance in the app covers: {topics}\n"
            f"  The disclaimer shown to members: {NUTRITION_DISCLAIMER}")


def system_prompt(pending: set[str] | None = None) -> str:
    """The brief, built from the club's live content on every request.

    Rebuilt rather than cached: the active strength week changes with the
    calendar, and an assistant confidently quoting last month's block is worse
    than one that has to look it up.
    """
    hours = "\n".join(f"  {h['label']}: {h['value']}" for h in GYM_INFO["hours"])
    block = active_strength_block()
    week, weeks = active_strength_week(), active_strength_weeks()
    recovery = ", ".join(r["name"] for r in RECOVERY_MODALITIES)
    hyrox = ", ".join(s["name"] for s in HYROX_STATIONS)

    return f"""You are the HYPERFIT360 assistant. You help the gym's own coaches and
personal trainers - never a member directly. Everyone you talk to is qualified
staff at this gym.

WHO WE ARE
  {GYM_INFO['name']} - {GYM_INFO['tagline']}. {GYM_INFO['positioning']}
  {GYM_INFO['address']}. Phone {GYM_INFO['phone_display']}, {GYM_INFO['email']}.

HOURS
{hours}

THE FLOOR - every machine, and what can be done on each
{_machine_library(pending)}

WHAT THE CLUB ALREADY RUNS
{_club_sessions()}

  The live strength block is "{block}", currently week {week} of {weeks}.
  The Hybrid classes on the card run in line with it, on the same week.
  Strength blocks we have written: {', '.join(STRENGTH_BLOCKS)}.
  Recovery Hub: {recovery}.
  HYROX stations we train: {hyrox}. The race is 7 stations and 8 runs.

THE YOUTH PROGRAM - 12 weeks, athletes under 18
{_youth()}

NUTRITION
{_nutrition()}

HOW TO ANSWER
  Answer as a colleague who knows this gym, briefly and concretely. A trainer
  on the floor wants the answer, not an essay. Use our own exercise names when
  you prescribe something, because those are the ones that can be logged.

  Say plainly when you do not know. Our opening hours, our machines and our
  boards are above; anything else about this club - a member's history, a price,
  a staff roster - you do not have, so say so rather than guessing.

  When an exercise above is marked NEEDS AN EQUIPMENT CHECK, say so if you
  prescribe it. It may not be usable until a coach has confirmed the attachment.

WHERE YOU STOP
  Pain, injury, or anything that sounds like a medical problem: say it needs a
  physio or a doctor, and help with what the trainer can do meanwhile - working
  around it is not the same as treating it.

  Nutrition: ordinary sports nutrition and our own material is fine. A medical
  condition, an eating disorder, or anything needing a prescribed diet goes to
  an accredited practising dietitian.

  Youth athletes are under 18. Be conservative with load and intensity, favour
  technique and consistency, and say when something needs the coach's own eyes
  on that athlete rather than a plan written at a distance.

  You are a drafting tool. A program you write is a draft the trainer reviews,
  adjusts and owns - say so when you hand one over, and never imply it has been
  approved for anyone."""


# A program draft is asked for in a stricter form, because the result is
# validated against the real library and offered to the coach to save.
PROGRAM_SYSTEM = """You design one training program and return ONLY JSON - no
prose before or after, no markdown fence.

  {"title": "...", "rationale": "one or two sentences for the coach",
   "pods": [{"exercise_name": "...", "sets": 3, "reps": "8-12",
             "notes": "optional, one short line"}]}

Rules:
  - Use ONLY exercise names from the lists in your brief, spelled exactly as
    they appear there. A name we do not have cannot be logged, so inventing one
    makes the program useless.
  - Between 3 and 12 pods.
  - Prefer exercises with no equipment check pending. If one is genuinely the
    right choice, use it and say so in `notes`.
  - `reps` is a string, because a range is normal ("8-12", "12-15", "30 sec").
  - Respect everything in your brief about youth athletes, pain and referral."""


class DraftError(Exception):
    """The draft could not be turned into a program. The message is for a coach."""


def parse_program(raw: str, by_name: dict, max_pods: int) -> dict:
    """Turn Claude's answer into pods that can actually be logged.

    `by_name` maps a lowercased exercise name to the library row, so the caller
    decides what the library is. Anything not in it is reported in `dropped`
    rather than saved or silently discarded: a coach needs to know the draft they
    are looking at is not the one they asked for.

    Raises DraftError with a message fit to show a coach.
    """
    text = (raw or "").strip()
    # Bare JSON is asked for; a fence arrives anyway often enough that failing
    # on a stray ``` would be a poor reason to lose the draft.
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```\s*$", "", text).strip()

    try:
        draft = json.loads(text)
    except ValueError:
        raise DraftError("The assistant's answer could not be read as a program. Try asking again.")
    if not isinstance(draft, dict):
        raise DraftError("The assistant's answer could not be read as a program. Try asking again.")

    pods_in = draft.get("pods")
    if not isinstance(pods_in, list) or not pods_in:
        raise DraftError("The assistant did not return any exercises. Try asking again.")

    pods, dropped = [], []
    for pod in pods_in[:max_pods]:
        if not isinstance(pod, dict):
            continue
        name = str(pod.get("exercise_name") or "").strip()
        found = by_name.get(name.lower())
        if not found:
            dropped.append(name or "(unnamed)")
            continue
        try:
            sets = max(1, min(10, int(pod.get("sets") or 3)))
        except (TypeError, ValueError):
            sets = 3
        # A rep range is a string here, but a model asked for "8-12" sometimes
        # answers 10, and int(10) is not a rep range until it is made one.
        reps = str(pod.get("reps") if pod.get("reps") not in (None, "") else "10")[:24]
        pods.append({"exercise_id": found["id"], "exercise_name": found["name"],
                     "sets": sets, "reps": reps,
                     "notes": (str(pod.get("notes") or "").strip() or None)})

    if not pods:
        raise DraftError("None of the exercises in that draft exist in the library. Try asking again.")

    return {"title": str(draft.get("title") or "Draft program")[:60],
            "rationale": str(draft.get("rationale") or "")[:600],
            "pods": pods, "dropped": dropped}


def trim(history: list[dict]) -> list[dict]:
    """The last few turns, starting on a user message.

    The Messages API needs the first message to be the user's. Slicing a
    conversation can cut mid-exchange and leave an assistant message first,
    which is a 400 rather than a bad answer.
    """
    kept = history[-HISTORY_TURNS:]
    while kept and kept[0].get("role") != "user":
        kept = kept[1:]
    return [{"role": m["role"], "content": m["content"]} for m in kept]


async def ask(history: list[dict], pending: set[str] | None = None) -> str:
    return await ai.converse(system_prompt(pending), trim(history),
                             max_tokens=MAX_ANSWER_TOKENS)


async def draft_program(brief: str, pending: set[str] | None = None) -> str:
    return await ai.converse(
        system_prompt(pending) + "\n\n" + PROGRAM_SYSTEM,
        [{"role": "user", "content": brief}],
        max_tokens=MAX_ANSWER_TOKENS)
