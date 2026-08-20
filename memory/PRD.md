# HyperFit Mitcham — Member Performance & Accountability

## Original problem statement
Cross-platform mobile app for HyperFit Mitcham (24/7 functional-training gym, VIC AU). Core concept = the **accountability loop**: member logs training + submits weekly check-in → risk rules flag them → coach sees them in a priority/at-risk queue and responds with a logged action item. Build both member and coach/admin sides. Dark performance-console brand (#080B0D base, #22E4E4 cyan accent, "HYPER" solid + "FIT" outline, serif motto "SELF. CARE. CLUB.").

## Architecture
- **Backend:** FastAPI + MongoDB (motor), modular: `db.py`, `security.py` (JWT + bcrypt + RBAC + staff MFA scaffold), `seed.py` (idempotent demo seed), `server.py` (routes). UUID string ids, `_id` stripped everywhere. Audit log on sensitive actions.
- **Frontend:** Expo Router, role-gated via AuthGate in `app/_layout.tsx`. Member tab group `(member)`, coach/admin tab group `(coach)`, shared stack routes `session/[id]` + `coach-member/[id]`. Barlow Condensed + DM Sans + Playfair fonts. gifted-charts + react-native-svg. react-native-keyboard-controller for forms.
- **AI:** Emergent LLM key → Claude Sonnet 4.6 for coach suggested-reply + weekly summary.

## User personas & roles
Member, Youth athlete (16–20, guardian-linked → auto-detected by DOB<18 in onboarding), Coach/PT, Admin/owner, External partner (scaffold), Guardian (scaffold). Least-privilege RBAC enforced (coach sees only own athletes; admin-only plan/user management).

## Core requirements (static)
Auth+onboarding (waiver/consent, guardian consent for minors) · Member home · 8-week six-pod strength logging (Tue Lower / Thu Upper) with previous-performance + charts · Weekly check-in with risk flags · Coach at-risk queue + reply/action item · Week1/Week12 testing · Admin configurable plans + retention transparency · AU privacy/child-safeguarding intent, audit logs, revocable consent.

## Implemented (2026-08-14 — MVP)
- JWT auth (member/coach/admin), register, /me; staff MFA scaffold. RBAC 403 matrix verified.
- Multi-step onboarding: DOB, goals, PAR-Q screening, injuries, emergency contact, pathway selection, guardian details + recorded consent for under-18s, waiver + AU privacy consent.
- Member home: today's session, weekly target ring, streak, check-in-due CTA, coach reply/action, snapshot, announcements.
- Six-pod session logging: load/reps/RPE steppers, previous performance beside current, completion + pain flag (audited), substitutions, sticky Save.
- Progress: weekly volume line, consistency bars, per-lift PB charts.
- Weekly check-in: training %, energy/sleep/stress/nutrition 1–5, soreness area+severity, weekly win, main barrier, help request; rule-based flags; submitted/answered states.
- Coach: at-risk priority queue (severity-sorted), member list + search, member timeline, respond with action item (response time logged), AI suggested reply + AI recap.
- Test recorder: Week1/Week12 batteries (General + Footballer), side-by-side % change comparison.
- Admin/owner: transparent retention (9 metrics w/ definitions + member drilldown), configurable plans (edit price/name/note/active), exercise & test libraries, audit log endpoint.
- Rich idempotent demo seed (coach Ella, admin Jarrod, member Sam + Jordan/Mia/Liam/Sophie/Noah(youth)/Ava(PT), 8-week program, 4 weeks of logs, flagged check-ins, Week1 assessment).
- Tests: 35/35 backend pytest passing; full frontend E2E verified.

## Backlog (prioritized)
### P1
- External partner (osteo/health coach) invite + consent-gated field-level access + access log UI.
- PT coach program builder UI (create/edit 12-week phased plans; backend model exists).
- Nutrition plans + habit tracking; online 30-min HIIT class library (streaming).
- Notification preferences + reminders (check-in due/overdue, PBs, at-risk staff alerts).
### P2
- Staff MFA enrollment UI (TOTP), password reset/email verification.
- Attendance/class-booking integration (confirm existing gym system first).
- CSV export of retention/audit; guardian portal view.
- Shareable Week1/Week12 progress report (PDF/link).

## Open decisions (left configurable per brief)
- Youth Performance $55 vs EarlyBird $55 clash — plans are admin-configurable.
- Recovery hub + boxing/HYROX tracking — out of MVP.
- Class-booking/door-access integration — pending confirmation of existing system.

## Next tasks
Partner consent module, PT program builder UI, notifications, nutrition/class library.

## Feature Update — Shareable Week 1 → Week 12 Progress Report (June 2026)
- Member Progress tab → "Week 1 → Week 12 Report" card → branded in-app report (hero, test comparison with % deltas, key lift start→best, sessions/volume/weeks stats).
- Coaches generate the same report from a member's detail page ("Report" button in testing card).
- Share: POST /api/report/share creates an idempotent public token; native share sheet on mobile, link copy/visible link on web.
- Public page GET /api/share/report/{token} — no login, dark HyperFit-branded HTML, privacy-trimmed: first name + performance only (wellbeing-category tests excluded).
- Seed v4 adds Week 12 retests for Sam (demo member) and Ava so reports demo fully.
- Verified: 12/12 new pytest + full E2E by testing agent (iteration_2.json), regression clean.

## MAJOR PIVOT — Progress-first refocus (June 2026)
User direction: "main purpose is tracking program progress." Membership removed; added access-code gate, HYROX program, nutrition, coach↔member chat.
- **Membership removed everywhere (UI):** onboarding pathway step gone (pathway now optional in backend); Admin plans management replaced by Access Codes; Profile membership card removed; retention trimmed of plan-only metrics. (Legacy /admin/plans endpoints left dormant.)
- **Exclusive access-code gate (admin-only codes):** members log in normally, then must scan a QR (expo-camera) OR enter a code on /unlock to unlock. Code types: "app" (unlocks whole app) + "program" (unlocks a specific program). New registrations start locked; seeded members pre-unlocked. Admin console generates/lists codes with QR + copy + deactivate. Demo codes HYPER-2026 / HYROX-GO.
- **HYROX Simulation program (open to all members):** 15 stations exactly per brief (runs=watch distance, ergs/sled/sandbag/farmers=metres, burpees/wall balls=reps; fixed weights sled 100kg, sandbag 20kg, farmers 24/16kg, wall balls 6/4kg). Per-station weekly tracking box; target time = 3:00 Wk1 → +10s/wk → 4:50 Wk12. Log + per-station progress views.
- **Nutrition page:** accordion guidance (meals/portions/hydration/habits) + daily habit checklist with streak. Includes general-vs-clinical disclaimer.
- **Coach ↔ member chat:** direct 1:1 threads, polling-based. Member tab + coach thread-list/detail.
- Member tabs now: Home · Train · Progress · Nutrition · Chat (profile via Home avatar). Coach tabs: Queue · Members · Chat · Tests · Reports.
- New deps: expo-camera, react-native-qrcode-svg, expo-clipboard. Seed bumped to v6.

## MAJOR RESTRUCTURE — Programs hub + 12-Week journey + AI Assistant (Aug 2026)
- Member app reorganised around a Programs hub (tab): 12 Week Program, Personal Trainer Program, Class Progression, HYROX Progression, Recovery, Nutrition, Partners. Member tabs: Home, Programs, Progress, Assistant, Coach.
- 12 Week Program = guided stage journey (Consult -> Program Design -> Testing/Week 1 -> 12-Week Progression -> Final Test) derived from real data; enrol CTA; progress bar; parent-email button.
- AI Assistant (Claude Sonnet 4.6 via Emergent key), IN ADDITION to human coach chat; grounded in the member's live context; helps with 12-week program, weekly check-ins and Q&A.
- Recovery changed to 1 session/week (ISO-week keyed) with weekly streak.
- Weekly coach check-ins scoped to 12-Week Program members only.
- Parent/guardian email on request (HYPERFIT360-branded summary via Emergent email; resilient to transient errors).
- Also earlier this batch: Forgot/Reset password (6-digit code via Emergent email), HYPERFIT360 rebrand + HF logo (app icon/splash/in-app), Health hub (now folded into Programs).
- Verified: 10/10 new backend tests + all frontend flows (testing agent iter 5). Seed v7.

## Feature: Nutrition Plans (Aug 2026)
- Members pick a GOAL (Fat Loss, Muscle Gain, HYROX Performance, General Health) → a STYLE (12 total) → a CALORIE level (1500–3000).
- Each plan shows computed daily macro targets (kcal/protein/carbs/fat) + AI-generated (Claude Sonnet 4.6, cached) breakfast/lunch/dinner/snack options, meal substitutions and a shopping list. Respects dietary style (vegan/vegetarian/low-carb).
- Selecting a plan saves it as the member's active nutrition plan (switchable), surfaced on the Nutrition screen.
- All plans shown as drafts pending Accredited Practising Dietitian (APD) review (disclaimer).
- Verified: 13/13 backend tests + all frontend flows (testing agent iter 6).
