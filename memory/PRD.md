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

## MAJOR RESTRUCTURE — PDF-driven 5-tab shell (HYPERFIT360 Final App Build Structure, June 2026)
User provided HYPERFIT360_Final_App_Build_Structure.pdf + H360_UI_Layouts_PDF.pdf and approved "full structure of layout and everything in PDF". Rebuilt member app to the PDF's 5-tab shell.
- **Member tabs now: HOME · PROGRAMS · HEALTH · H360 AI · PROFILE** (`(member)/_layout.tsx`). All other screens are hidden stack/tab routes (href:null).
- **HOME** (`index.tsx`): greeting+date, Today card (program·week + work interval + Start Session + weekly ring), At-a-glance (Readiness/Nutrition/Recovery), Quick Actions grid (Strength Lab/Nutrition/Recovery/Message Coach), check-in/coach-update, Latest Progress, weekly consistency. Driven by extended `GET /api/member/home` (added `glance`, `interval`, `latest_progress`).
- **PROGRAMS** (`programs.tsx` via new `GET /api/member/programs`): active pathway cards w/ progress bars — Strength Lab, HYROX, Personal Training, 12-Week Personalised (+ Youth Athlete for youth role); "N ACTIVE" badge.
- **Strength Lab** (`strength.tsx`, new): today's pods list + Start Session → `/session/[id]` (reuses existing pod logger).
- **Youth Athlete** (`youth.tsx`, new): current focus, weekly stats, weekly check-in CTA, coach/guardian update + parent email.
- **HYROX** (`hyrox.tsx`): rebuilt log header to PDF — Current Work Interval (big) + Next Week, Weekly Progression grid W1–W12 (3:00→4:50), Session Order (15 activities), keeps per-station logging + progress tab.
- **HEALTH** (`health.tsx`): hub with Nutrition/Recovery/Partners cards + live summaries.
- **Nutrition** (`nutrition.tsx`): Today-first — calorie ring, macro bars, meal slots (Breakfast/Lunch/Dinner/Snacks) with ADD/LOGGED modal logging. New `GET /api/member/nutrition/today` + `POST /api/member/nutrition/log-meal` (collection `nutrition_daily`; macros consumed estimated from consumed kcal × plan split). Plan selection secondary.
- **Recovery** (`recovery.tsx`): readiness model — sleep stepper + energy/soreness/stress/mood 1-5 + recovery activities (cold/hot plunge, sauna, mobility, boots, rest day) + 7-day readiness trend. New `GET /api/member/recovery/daily` + `POST /api/member/recovery/daily-log` (collection `recovery_daily`; `compute_readiness()` in content.py). Old weekly recovery endpoints left dormant.
- **Partners** (`partners.tsx`): APPROVED badge + filter chips (ALL/OSTEO/NUTRITION/PHYSIO/RECOVERY); PARTNERS catalog expanded in content.py.
- **H360 AI** (`assistant.tsx`): renamed/rebuilt — ONLINE badge, Current Context card, Quick Actions, chat (Claude Sonnet 4.6 via Emergent key). Footer: reviewable by coaches/admins.
- **PROFILE & Settings** (`profile.tsx`): grouped expandable rows (Personal Info, Health & Limitations, Notifications, Connected Apps, Privacy & Consent, Guardian [youth], Help & Support, About) + Sign Out.
- UI kit: added `ProgressBar` to `src/ui.tsx`.
- Test member created for QA (live DB): testmember@hyperfit.com.au / Test1234# (script `backend/make_test_member.py`).
- Verified: 17/17 new backend pytest + all 5-tab frontend flows (testing agent iter 7). Kept email/password + QR auth (no social login).
- Open housekeeping (non-blocking): split server.py into routers; update backend/tests/conftest.py stale creds; login screen Google/Apple buttons in PDF intentionally deferred.

## Update (Aug 2026) — Classes, Heart rate, 2-machine pods, 12-week weekly recovery, Coach-PT assistant, Nutrition Warehouse
- CLASSES (Programs tab): Engine (cardio), Hybrid, Strength (Upper & Lower), HYROX, Boxing — all tracked as pod/station sessions (6 pods, 3 working sets × 10 reps). Logos to be supplied by client (engine/strength/hyrox/hybrid/boxing); mapped in frontend/src/class-logos.ts (icon fallback until images added). Backend: content.py CLASS_TYPES + CLASS_SESSION_DEFS; non-destructive seed.ensure_classes() (startup) upserts class programs/sessions/exercises + adds 2-machine spots to Leg Press & Lat Pulldown. Endpoints: GET /api/member/classes, GET /api/member/classes/{key}. Screens: programs.tsx (Classes hub) + class-detail.tsx.
- 2-MACHINE PODS: a pod may declare 2 machines; session logger renders a separate set-group per machine (Machine 1 / Machine 2), each set stores a `machine` label.
- HEART RATE: manual Avg + Max BPM per session (WorkoutLogIn.avg_bpm/max_bpm), captured on the session logger, persisted & reloaded. workout-log id is now per-session (log_{uid}_{session_id}_{week}).
- 12-WEEK WEEKLY RECOVERY: GET/POST /api/member/twelve-week/recovery (once-a-week readiness: sleep/energy/soreness/stress/mood 1-5 + activities + notes), stored in recovery_weekly by member+week; twelve-week.tsx "Weekly recovery check" card + modal.
- ASSISTANT: reframed as "COACH H360" — high-performing S&C coach & PT running a weekly check-in (review, on-track assessment, target macros, next-7-day exercise focus, accountability questions). Remains inside the 12-week program only (not in main nav). Plain-text output enforced; youth-safe branch for youth_athlete role.
- PARTNERS: added Nutrition Warehouse Ringwood (nutrition, Visit website → ringwood page); logo assets/images/partner-nutriwarehouse.png. (Adrian Addamo coaching partner already live.)
- Verified: testing agent iteration 8 — 22/22 backend pass + frontend flows (Classes hub, Engine detail 2× 2-MACHINE badges, session Machine 1/2 groups + Heart rate, 12-week weekly recovery modal). Data safety: 3 real user accounts preserved (isolated qa_member used then deleted).
- PENDING (next phase, user-approved scope): coach-built fully custom per-member program ("personal design of each individual's program"). Client to supply class logos (engine/strength/hyrox/hybrid/boxing).

## Update (Jun 2026 fork) — Login JSON-parse fix + AI bot renamed "Coach Check Ins"
- BUG FIX: device login showed "JSON Parse error: Unexpected character: p" — root cause: forked session changed the preview URL; devices on the stale link received plain-text (non-JSON) responses and api.ts crashed on unguarded JSON.parse. Fixed src/api.ts handle() to try/catch parse and throw friendly ApiError ("Can't reach the HYPERFIT360 server… reopen from latest link"). Verified login e2e on current URL (admin → coach dashboard, no parse error).
- RENAME: "Assessment Assistant" → "Coach Check Ins" in both areas: twelve-week.tsx card, youth.tsx card, and assistant.tsx header/subtitle/welcome/placeholder. No pods/sets or other behavior touched (per user instruction).
- NEXT (user-stated, questions pending answers): sauna/hot-cold bath recovery-room system — room bookings, in-room safety alert button → admin alert, and PA/voice announcements to patrons (proposed: mounted room tablet with push-to-talk voice or TTS announcements). Awaiting user's answers on label choice, alert routing, and tablet approach.

## Update — Official class logos integrated (4 of 5)
- Client supplied white-on-black logos: Engine, Strength Lab, Hybrid, HYROX → saved as frontend/assets/images/class-{engine,strength,hybrid,hyrox}.png and enabled in src/class-logos.ts.
- Logo tiles now use black background (#000, overflow hidden) with resizeMode=contain so full logo shows (hub 54×54 tile; class-detail wide 168×84 banner tile).
- Boxing logo still pending from client — Boxing card keeps icon fallback until supplied.
- Verified via QA member screenshots (Classes hub + Engine detail); QA member deleted after, 3 real users preserved.

## Update — Boxing → "Hyper Chamber Boxing" (5 chamber sessions with logos)
- Boxing class renamed "Hyper Chamber Boxing" (tag "5 Chambers"); RUMBLE logo on the class card (assets/images/class-boxing.png — swap if client prefers another).
- 5 sessions replace the old 2: TEMPO (pace/rhythm), STRIDE (running/engine), SWEAT (max conditioning), SKILL (technique/reaction), RUMBLE (power rounds) — each 6 pods × 3×10, with 2-machine pods, ids sess_hc_*. Old sess_boxing_a/b docs deleted in ensure_classes (no logs existed).
- Per-session logos: content.py SESSION_LOGOS → session doc `logo` field (seed) → returned by GET /api/member/classes/{key} → rendered in class-detail.tsx session tiles (52×52 black tile, contain). Assets: hc-{tempo,stride,sweat,skill,rumble}.png; keys hc_* in src/class-logos.ts.
- Client says 4 MORE Hyper Chamber session logos are coming — when supplied, add new session defs + SESSION_LOGOS entries + assets + class-logos keys (structure is extensible).
- Verified via QA member screenshots (hub card, 5-session detail w/ logos, TEMPO logger pods + Machine 1/2). QA member deleted; 3 real users preserved.


## Update (Jun 2026) — Feature batch: metrics, boxing, recovery, community events, 12-week 6/wk, AI follow-ups, home showcase
- **Session metrics (Strength + Engine/Hybrid/Strength/HYROX classes):** session logger now captures MEPs, Effort (free number), Duration (min), KCal + a notes box (replaced the Heart-rate card). Backend WorkoutLogIn + workout_logs doc store meps/effort/duration_min/kcal/session_notes; reloaded via GET /member/session existing_log. Files: server.py, session/[id].tsx.
- **Boxing simplified:** "Hyper Chamber Boxing" reverted to a single **Boxing** class (tag "Heart Rate", route /(member)/boxing, no pods/machines/chambers). New endpoints GET/POST /api/member/boxing[/log] (avg/max BPM + notes + history, collection boxing_logs). content.py CLASS_TYPES boxing route-based; CLASS_SESSION_DEFS/SESSION_LOGOS hc_* removed; ensure_classes deletes sess_hc_*. New screen (member)/boxing.tsx.
- **Recovery revamp:** RECOVERY_ACTIVITIES now = Recovery Boots(target 1), Hot Plunge(3), Cold Plunge(3), Sauna(1); Mobility & Rest Day REMOVED. Each activity = rounds counter (x/target) + minutes input. recovery_daily stores activity_log {key:{rounds,minutes}}. Files: content.py, server.py (RecoveryDailyIn + daily/daily-log), recovery.tsx.
- **Community events:** coach/admin post upcoming events (title/date/details, text-only, collection community_events). Endpoints GET/POST(staff)/DELETE(staff) /api/community/events. UPCOMING EVENTS horizontal section + Add modal in CommunityRoom.tsx.
- **12-Week Program = 6 sessions/week:** new program prog_12wk (12 weeks) with Mon Upper, Thu Lower (strength), Tue/Fri Running, Wed/Sat Endurance. Running/Endurance are metrics-only (empty pods). Enroll sets program_id=prog_12wk. twelve-week endpoint returns week_sessions (category+logged); twelve-week.tsx lists them tappable to the session logger. content.py TWELVE_WEEK_*, seed.ensure_classes (idempotent, non-destructive).
- **Final report recipient (coach choice):** new endpoint POST /api/coach/member/{id}/send-report {recipient: member|parent, email?} emails a branded report + public share link. report.tsx has a "Send Report to…" modal with Member/Parent chooser; coach-member/[id].tsx now shows an always-visible "12-Week Progress Report → Open Report" card (previously the Report button was hidden behind has_baseline).
- **AI chatbot follow-ups:** _member_context adds attendance signals (sessions done vs planned this week, days since last session, inactivity ≥4 days); assistant system prompt does gentle non-judgemental follow-ups ("How's your program going?", "You missed a session — what happened?"). New quick actions in assistant.tsx.
- **Home showcase:** index.tsx adds "Explore HYPERFIT360" cards (Programs, 12-Week, Community, Recovery, Nutrition) with short descriptions.
- Verified: testing agent iteration 9 — 18/18 backend pytest + all frontend flows PASS. Data safety: 3 real users preserved; temp QA member testmember@hyperfit.com.au / Test1234# (12-week enrolled) kept for member-side preview (recreate via make_test_member.py).

## Update (Jun 2026) — Height/Weight in profile + Health & Tracking + Home redesign
- **Profile height & weight:** new POST /api/member/profile (height_cm/weight_kg → profile) + editable "Height & Weight" card in profile.tsx with live BMI. Auth refresh() reloads /auth/me.
- **Health & Tracking** (new screen (member)/health-tracking.tsx, route registered href:null): body stats (weight/height inputs + BMI), weight TREND chart (normalized bars over last ≤14 logged weights), daily metrics (sleep hrs, steps, resting HR inputs + water glasses +/- counter). Backend collection health_logs (by member+date); GET /api/member/health-tracking (height from profile, latest_weight, bmi, metrics, trend) + POST /api/member/health-tracking/log (partial MERGE update, height writes to profile). Also added a "Health & Tracking" HubCard in health.tsx.
- **Home redesign (index.tsx):** removed the 4 quick-action tiles; kept greeting + Today + At-a-glance + check-in/coach/latest-progress + weekly consistency, then a "What we provide" list of 9 larger service cards (icon+name+one-line desc, tappable): Programs & Classes, 12-Week Program, Boxing, Health & Tracking, Recovery, Nutrition, Community, AI Coach Check-Ins, Progress Report. Fixed Ionicons name (trophy) + testID slug regex to keep digits.
- Verified: testing agent iteration 10 — 8/8 backend pytest + all frontend flows PASS (partial-merge, BMI, trend, water=0, auth guard; home 9-card nav; health-tab hub). Data safety: 3 real users + temp QA member preserved.


## Update (Jun 2026) — UI trims
- Recovery: removed Energy/Soreness/Stress/Mood ratings (Sleep only; readiness now sleep-based). recovery.tsx.
- HYROX (hyrox.tsx): removed Log/Progress tabs, week-chip row and Current Work Interval card; screen opens at Weekly Progression. Progress tab dropped.
- 12-Week (server.py twelve_week): merged Consult + Program Design into one stage "Consult / Program Design".
- Home (index.tsx): removed Today/Start Session card, At-a-glance, check-in/coach, latest progress and weekly consistency — only greeting + "What we provide" list remains.

## Update (Jun 2026) — AI coaches (Youth + Member), safety escalation, alerts, owner dashboard
- TWO AI personas in _persona_system() by role: Hyperfit Youth Coach (youth_athlete) vs Hyperfit Coach (member). Both always identify as AI, use Acknowledge->Clarify->Coach->Act->Check voice, weekly-review + proactive follow-up, plain-text style, honesty (no invented business data), and role-specific safety/handover wording.
- Safety scanner _scan_safety(): emergency (self-harm/suicide, chest pain/breathing/collapse/overdose), urgent (eating-disorder signs, acute injury/clinical), coach_review (persistent low mood). On flag: assistant_send switches reply to safe pathway (000 for emergencies) via risk_line in system prompt AND auto-creates db.ai_alerts via _create_ai_alert().
- AI Alerts feed: GET /api/coach/ai-alerts (severity-sorted + open_count), POST /api/coach/ai-alerts/{id}/resolve. Surfaced as AI SAFETY ALERTS section on Coach Queue ((coach)/index.tsx) with Open member + Mark resolved.
- Automated nudges: _maybe_proactive_nudge() on GET /member/assistant inserts a missed-session/inactivity message (proactive=true) once/day (db.ai_nudges dedup); escalates coach alert on 2+ misses / 6+ inactive days.
- Owner dashboard = admin/retention now includes attendance_rate (completed/planned this week) and ai_alerts (open count) metrics (admin.tsx Owner console). Owner reuses admin login.
- assistant.tsx: header shows persona name by role + explicit AI-identity/000 disclaimer.
- Home: confirmed no Complete check-in (removed prior update).
- Verified: testing agent iteration 11 — 5/5 backend pytest + all frontend flows PASS.
- Note: full brief governance (guardian consent, clinical/safeguarding sign-off, live timetable/pricing knowledge base, voice I/O) intentionally OUT OF SCOPE — needs human/legal/clinical review before real youth launch.

## Update (Jun 2026) — Emergent-managed Google sign-in
- Backend: POST /api/auth/session exchanges Emergent session_id (X-Session-ID -> demobackend.emergentagent.com) for a 7-day session_token; upserts user by email (reuses id, no dupes); new users role=member/app_unlocked=false/onboarded=false. security.current_user now accepts BOTH JWT and Google session_token (user_sessions lookup, tz-aware expiry). Startup creates user_sessions indexes (session_token unique, user_id, expires_at TTL).
- Frontend: auth.tsx adds loginWithGoogle() (platform-aware redirect: WebBrowser.openAuthSessionAsync on native, window.location on web), cold-start + hot deep-link + web-hash handling, single-use session_id dedupe, token stored via storage.secureSet under TOKEN_KEY. login.tsx adds "Continue with Google" button under an or-divider.
- Coexists with existing email/password JWT auth; logout clears the token for both.
- Verified: invalid session_id -> 401; dual-auth (valid Google token -> /auth/me OK, expired -> 401); login button renders. Full Google round-trip must be tested on preview/device (cannot be automated).

## Update (Jun 2026) — Strength Lab Lower Body rebuilt to coach 6-week block
- content.py LOWER_BODY_SESSION: 7 pods (Trap Bar Deadlifts, Barbell Hip Thrust, Bulgarian Split Squats, Heel-Elevated Goblet Squats, Leg Press & Hamstring Curl [dual machine], Standing Calf Raises, Core [Bicycle Abs/Russian Twists 30s ON-OFF x3]). 4 working sets x 8 reps; block meta {weeks6, station 5min, 30s change-over}.
- Applied non-destructively in seed.ensure_classes (replace sess_lower + upsert exercises); LOWER_PODS untouched (ensure overrides on startup). No user/log wipe.
- session/[id].tsx: now renders per-pod coaching cues (pod.notes bullets) + a 6-Week Strength Block banner (block chips).
- Verified via API + screenshots (banner, cues, Pod5 dual machine).

## Update (Jun 2026) — Strength Lab Upper Body rebuilt to coach 6-week block
- content.py UPPER_BODY_SESSION: 7 pods (Bent Over Barbell Row, Incline Barbell Bench Press, Chest Pec Fly + Lat Pulldown superset [dual], Arnold Press, Lateral + Front Raise superset [dual], Barbell Bicep Curl, Core Finisher [Plate Pass Crunches/Plate Twists dual]). 4 working sets x 8 reps, 5 min/pod, 6-week block.
- ensure_classes now applies BOTH LOWER_BODY_SESSION and UPPER_BODY_SESSION non-destructively + upserts exercises (removed obsolete ex_pulldown machine tweak).
- Reuses existing session logger cues + block banner + dual-machine rendering. Verified via API + screenshot.

## Update (Jun 2026) — MyZone tracking (shared card) on Engine/Hybrid/Strength, HYROX & Boxing
- Added MyZone logo asset frontend/assets/images/myzone.png (user-supplied red-circle logo).
- New reusable src/myzone.tsx MyZoneMetrics component (branded black card + logo): MEPs, Effort (%), Duration (min input, shows Xh Ym), Kcal. Members manually enter belt data. Helpers emptyMyZone/myZoneFromLog/myZonePayload.
- session/[id].tsx: replaced the old Session metrics card with MyZoneMetrics (covers Engine/Hybrid/Strength classes + Strength Lab Upper/Lower). Notes kept in a separate card.
- hyrox.tsx: MyZoneMetrics card added at top; backend HyroxLogIn + hyrox_logs now store meps/effort/duration_min/kcal, hyrox_overview returns metrics.
- boxing.tsx: replaced heart-rate card with MyZoneMetrics; BoxingLogIn + boxing_logs now store the 4 MyZone metrics (dropped avg/max BPM). History shows MEPs/Effort/Kcal.
- Verified: all 3 endpoints persist + reload metrics; card renders per MyZone reference. No new programs added.

## Update (Jun 2026) — 24/7 AI coach card on Home
- GET /api/member/home-coach: account-aware proactive line prioritised as missed/inactive > nutrition-not-logged > check-in due > recovery-not-logged > positive progress; returns coach_name (youth/member), message, unread count. Also seeds a chat nudge via _maybe_proactive_nudge.
- assistant_history now marks assistant messages seen (clears Home unread badge).
- index.tsx: Home coach card (sparkles avatar + unread badge + 24/7 status + contextual message) taps to /(member)/assistant. Fixed Boxing showcase description to MyZone.
- Verified backend (contextual follow-up + unread) and on-screen.
