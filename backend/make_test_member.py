import requests, json

B = "http://localhost:8001/api"

def p(label, r):
    print(label, r.status_code, (r.text[:160] if r.status_code >= 300 else "ok"))
    return r

# 1. admin login
r = requests.post(f"{B}/auth/login", json={"email": "admin@hyperfit.com.au", "password": "Hyperfit9#"})
p("admin login", r)
atok = r.json()["access_token"]
ah = {"Authorization": f"Bearer {atok}"}

# 2. create app access code
r = requests.post(f"{B}/admin/access-codes", headers=ah, json={"type": "app", "label": "e2e-test", "reusable": True})
p("create code", r)
code = r.json()["code"]
print("CODE:", code)

# 3. register member
member = {"email": "testmember@hyperfit.com.au", "mobile": "0400000001", "password": "Test1234#", "name": "AJ Tester"}
r = requests.post(f"{B}/auth/register", json=member)
if r.status_code >= 300:
    # already exists -> login
    r = requests.post(f"{B}/auth/login", json={"email": member["email"], "password": member["password"]})
p("register/login member", r)
mtok = r.json()["access_token"]
mh = {"Authorization": f"Bearer {mtok}"}

# 4. redeem app code
r = requests.post(f"{B}/access/redeem", headers=mh, json={"code": code})
p("redeem", r)

# 5. onboarding
ob = {"dob": "1996-05-20", "emergency_contact": {"name": "Sam Tester", "phone": "0400000002"},
      "goals": ["Fat loss", "HYROX"], "waiver_accepted": True, "privacy_accepted": True,
      "par_q": {}, "sharing": {"coach": True}}
r = requests.post(f"{B}/onboarding", headers=mh, json=ob)
p("onboarding", r)

# 6. seed some member data so screens have content
# hyrox week 1 + 2
for wk in (1, 2):
    entries = [{"n": n, "value": (700 + wk * 10) if n in (1,3,5,7,9,11,13,15) else (900 + wk * 20)} for n in range(1, 16)]
    r = requests.post(f"{B}/member/hyrox/log", headers=mh, json={"week": wk, "entries": entries})
p("hyrox logs", r)

# recovery daily
r = requests.post(f"{B}/member/recovery/daily-log", headers=mh,
                  json={"sleep_hours": 7.5, "energy": 4, "soreness": 2, "stress": 2, "mood": 4,
                        "activities": ["sauna", "mobility"], "notes": "felt good"})
p("recovery daily", r)

# nutrition plan select + a meal
r = requests.post(f"{B}/member/nutrition-plan/select", headers=mh,
                  json={"goal_key": "fat_loss", "plan_key": "balanced_fat_loss", "calorie": 2300})
p("nutrition select", r)
r = requests.post(f"{B}/member/nutrition/log-meal", headers=mh, json={"slot": "breakfast", "kcal": 420})
r = requests.post(f"{B}/member/nutrition/log-meal", headers=mh, json={"slot": "lunch", "kcal": 560})
p("meal log", r)

# enrol 12-week
r = requests.post(f"{B}/member/twelve-week/enroll", headers=mh, json={})
p("twelve-week enroll", r)

print("DONE. member:", member["email"], member["password"])
