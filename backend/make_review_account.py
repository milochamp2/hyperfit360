"""Create (or repair) the App Store / Google Play review account.

Reviewers need a login that goes straight past the access-code gate and
onboarding into an app with some history in it. An empty app with a locked
door in front of it is the most common "incomplete app" rejection.

It uses the public API rather than the database, so it works against
production exactly as a member would, and it is safe to run again: reviewers
often test Delete Account, and this puts the account back.

    REVIEW_API=https://api.hyperfit.com.au \
    REVIEW_ADMIN_EMAIL=admin@hyperfit.com.au REVIEW_ADMIN_PASSWORD=... \
    REVIEW_PASSWORD=...   (optional; a strong one is generated if unset)
    python make_review_account.py

The password is printed once, for the App Review notes. It is not stored here.
"""
import os
import secrets
import string
import sys
from datetime import date, timedelta

import requests

API = (os.environ.get("REVIEW_API") or "http://127.0.0.1:8001").rstrip("/") + "/api"
EMAIL = os.environ.get("REVIEW_EMAIL") or "appreview@hyperfit.com.au"
NAME = "Apple Review"
TIMEOUT = 90                    # a cold Render instance can take a while to wake


def _fail(msg: str):
    print(f"FAILED: {msg}")
    sys.exit(1)


def _password() -> str:
    # No look-alike characters: a reviewer types this from the notes by hand.
    alphabet = "".join(c for c in string.ascii_letters + string.digits if c not in "0O1lI")
    return "Review-" + "".join(secrets.choice(alphabet) for _ in range(10))


def _post(path, token=None, **body):
    h = {"Authorization": f"Bearer {token}"} if token else {}
    return requests.post(f"{API}{path}", json=body, headers=h, timeout=TIMEOUT)


def _get(path, token):
    return requests.get(f"{API}{path}", headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT)


def main():
    admin_email = os.environ.get("REVIEW_ADMIN_EMAIL")
    admin_pw = os.environ.get("REVIEW_ADMIN_PASSWORD")
    if not admin_email or not admin_pw:
        _fail("set REVIEW_ADMIN_EMAIL and REVIEW_ADMIN_PASSWORD")

    r = _post("/auth/login", email=admin_email, password=admin_pw)
    if r.status_code != 200 or "access_token" not in r.json():
        _fail(f"admin sign-in: {r.status_code} {r.text[:200]}")
    admin = r.json()["access_token"]

    password = os.environ.get("REVIEW_PASSWORD") or _password()
    r = _post("/auth/register", email=EMAIL, password=password, name=NAME)
    if r.status_code == 409:
        r = _post("/auth/login", email=EMAIL, password=password)
        if r.status_code != 200:
            _fail("the review account already exists with a different password. "
                  "Set REVIEW_PASSWORD to it, or delete the account in the app first.")
    elif r.status_code != 200:
        _fail(f"register: {r.status_code} {r.text[:200]}")
    token, user = r.json()["access_token"], r.json()["user"]
    print(f"account: {EMAIL} ({user['id']})")

    # Unlock with a single-use code tied to this account, then switch the code
    # off, so there is no working code lying around afterwards.
    if not user.get("app_unlocked"):
        r = _post("/admin/access-codes", admin, type="app", label="App Store review account",
                  reusable=False, member_id=user["id"])
        if r.status_code != 200:
            _fail(f"access code: {r.status_code} {r.text[:200]}")
        code = r.json()
        code_id, code_value = code.get("id"), code.get("code")
        r = _post("/access/redeem", token, code=code_value)
        if r.status_code != 200:
            _fail(f"redeem: {r.status_code} {r.text[:200]}")
        requests.delete(f"{API}/admin/access-codes/{code_id}",
                        headers={"Authorization": f"Bearer {admin}"}, timeout=TIMEOUT)
        print("unlocked")

    if not _get("/auth/me", token).json().get("onboarded"):
        r = _post("/onboarding", token,
                  dob="1990-05-14",
                  emergency_contact={"name": "HYPERFIT360 Front Desk", "phone": "0421 327 425",
                                     "relationship": "Gym"},
                  goals=["Build strength", "General fitness"],
                  training_history="Trains 3 times a week",
                  injuries="", restrictions="",
                  preferred_days=["tuesday", "thursday", "saturday"],
                  par_q={q: False for q in ("heart", "chest_activity", "dizzy", "joint", "meds")},
                  waiver_accepted=True, privacy_accepted=True, sharing={})
        if r.status_code != 200:
            _fail(f"onboarding: {r.status_code} {r.text[:200]}")
        print("onboarded")

    _post("/member/profile", token, height_cm=178, weight_kg=80)

    # Two weeks of Strength Lab, read from the live session sheets so the ids
    # always match what production serves.
    logged = 0
    for week in (1, 2):
        for sid, day in (("sess_lower", "tuesday"), ("sess_upper", "thursday")):
            r = _get(f"/member/session/{sid}?week={week}", token)
            if r.status_code != 200:
                continue
            s = r.json()["session"]
            entries = []
            for pod in s.get("pods", []):
                if pod.get("track", "sets") != "sets":
                    entries.append({"exercise_id": pod["exercise_id"], "exercise_name": pod["exercise_name"],
                                    "sets": [], "completed": True})
                    continue
                load = 20 + 5 * week
                entries.append({"exercise_id": pod["exercise_id"], "exercise_name": pod["exercise_name"],
                                "completed": True,
                                "sets": [{"load": load, "reps": 10, "rpe": 7} for _ in range(pod.get("sets") or 3)]})
            r = _post("/member/workout-log", token, session_id=sid, session_title=s.get("title", sid),
                      week=week, day=day, entries=entries, session_rpe=7, duration_min=45)
            logged += r.status_code == 200
    print(f"workouts logged: {logged}")

    # A week of recovery and health entries, so those screens have trends.
    for i in range(6, -1, -1):
        d = (date.today() - timedelta(days=i)).isoformat()
        _post("/member/recovery/daily-log", token, date=d, sleep_hours=7 + (i % 2) * 0.5,
              energy=4, soreness=2, stress=2, mood=4,
              activities=["sauna"] if i % 3 == 0 else [], activity_log={})
        _post("/member/health-tracking/log", token, date=d, weight_kg=80 - i * 0.1,
              sleep_hours=7.5, water_glasses=8, steps=8000 + i * 250)
    print("recovery and health history added")

    me = _get("/auth/me", token).json()
    assert me.get("app_unlocked") and me.get("onboarded"), me
    print("\nREADY. Put these in App Store Connect > App Review Information:")
    print(f"  Username: {EMAIL}")
    print(f"  Password: {password}")


if __name__ == "__main__":
    main()
