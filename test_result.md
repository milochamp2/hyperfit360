#====================================================================================================
# START - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================

# THIS SECTION CONTAINS CRITICAL TESTING INSTRUCTIONS FOR BOTH AGENTS
# BOTH MAIN_AGENT AND TESTING_AGENT MUST PRESERVE THIS ENTIRE BLOCK

# Communication Protocol:
# If the `testing_agent` is available, main agent should delegate all testing tasks to it.
#
# You have access to a file called `test_result.md`. This file contains the complete testing state
# and history, and is the primary means of communication between main and the testing agent.
#
# Main and testing agents must follow this exact format to maintain testing data. 
# The testing data must be entered in yaml format Below is the data structure:
# 
## user_problem_statement: {problem_statement}
## backend:
##   - task: "Task name"
##     implemented: true
##     working: true  # or false or "NA"
##     file: "file_path.py"
##     stuck_count: 0
##     priority: "high"  # or "medium" or "low"
##     needs_retesting: false
##     status_history:
##         -working: true  # or false or "NA"
##         -agent: "main"  # or "testing" or "user"
##         -comment: "Detailed comment about status"
##
## frontend:
##   - task: "Task name"
##     implemented: true
##     working: true  # or false or "NA"
##     file: "file_path.js"
##     stuck_count: 0
##     priority: "high"  # or "medium" or "low"
##     needs_retesting: false
##     status_history:
##         -working: true  # or false or "NA"
##         -agent: "main"  # or "testing" or "user"
##         -comment: "Detailed comment about status"
##
## metadata:
##   created_by: "main_agent"
##   version: "1.0"
##   test_sequence: 0
##   run_ui: false
##
## test_plan:
##   current_focus:
##     - "Task name 1"
##     - "Task name 2"
##   stuck_tasks:
##     - "Task name with persistent issues"
##   test_all: false
##   test_priority: "high_first"  # or "sequential" or "stuck_first"
##
## agent_communication:
##     -agent: "main"  # or "testing" or "user"
##     -message: "Communication message between agents"

# Protocol Guidelines for Main agent
#
# 1. Update Test Result File Before Testing:
#    - Main agent must always update the `test_result.md` file before calling the testing agent
#    - Add implementation details to the status_history
#    - Set `needs_retesting` to true for tasks that need testing
#    - Update the `test_plan` section to guide testing priorities
#    - Add a message to `agent_communication` explaining what you've done
#
# 2. Incorporate User Feedback:
#    - When a user provides feedback that something is or isn't working, add this information to the relevant task's status_history
#    - Update the working status based on user feedback
#    - If a user reports an issue with a task that was marked as working, increment the stuck_count
#    - Whenever user reports issue in the app, if we have testing agent and task_result.md file so find the appropriate task for that and append in status_history of that task to contain the user concern and problem as well 
#
# 3. Track Stuck Tasks:
#    - Monitor which tasks have high stuck_count values or where you are fixing same issue again and again, analyze that when you read task_result.md
#    - For persistent issues, use websearch tool to find solutions
#    - Pay special attention to tasks in the stuck_tasks list
#    - When you fix an issue with a stuck task, don't reset the stuck_count until the testing agent confirms it's working
#
# 4. Provide Context to Testing Agent:
#    - When calling the testing agent, provide clear instructions about:
#      - Which tasks need testing (reference the test_plan)
#      - Any authentication details or configuration needed
#      - Specific test scenarios to focus on
#      - Any known issues or edge cases to verify
#
# 5. Call the testing agent with specific instructions referring to test_result.md
#
# IMPORTANT: Main agent must ALWAYS update test_result.md BEFORE calling the testing agent, as it relies on this file to understand what to test next.

#====================================================================================================
# END - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================



#====================================================================================================
# Testing Data - Main Agent and testing sub agent both should log testing data below this section
#====================================================================================================
## Feature: Nutrition Plans (goal → style → calories, AI-generated meals) (Aug 2026)
- content.py: NUTRITION_GOALS (4 goals × 3 styles = 12 plans, macro split + diet + points), CALORIE_LEVELS [1500..3000], macro_targets(), find_nutrition_plan(), NUTRITION_PLAN_DISCLAIMER (APD review).
- Backend: GET /api/member/nutrition-plans (catalog+active+levels+disclaimer); GET /api/member/nutrition-plan?plan=&calorie= (computes macros; AI-generates meals/subs/shopping via Claude Sonnet 4.6, CACHED in db.nutrition_plan_cache by plan:calorie; is_active + status draft_pending_review); POST /api/member/nutrition-plan/select {goal_key,plan_key,calorie} → saves user.nutrition_plan.
- Frontend (href:null under Programs → Nutrition): nutrition-plans.tsx (goal accordion → plan → calorie chips), nutrition-plan.tsx (macros grid + meals + subs + shopping list + disclaimer + Set as my plan). nutrition.tsx shows active-plan / choose-plan card.
- Verified by main agent (curl+screenshot): catalog, macros (1900 fat-loss=190P/166C/53F), AI gen (AU meals, 16 shop items, 4 subs), dietary respect (plant_muscle=vegan), select persists, detail screen renders.


## Feature: Programs hub restructure + 12-Week journey + AI Assistant + weekly Recovery + Parent email (Aug 2026)
Seed bumped to v7. Sam (u_member), Jordan, Mia = twelve_week_enrolled=True.
### Backend (server.py)
- public_user + register now include twelve_week_enrolled. coach_queue now filters to twelve_week_enrolled members ONLY (check-ins scoped to 12-Week Program).
- 12-Week Program: GET /api/member/twelve-week (derives 5 stages Consult/Program Design/Testing(Wk1)/12-Week Progression/Final Test from enrolled+program+assessments+workout weeks; returns current_week, stages_done); POST /api/member/twelve-week/enroll.
- AI Assistant (Claude Sonnet 4.6 via emergentintegrations + EMERGENT_LLM_KEY): GET /api/member/assistant (history from db.ai_messages), POST /api/member/assistant {text} (grounds on _member_context: name, enrolment, current week, latest check-in; keeps last ~12 msgs; graceful fallback on LLM error). NOTE: _assistant_reply needs `import os` locally (fixed).
- Recovery changed DAILY→WEEKLY (1 session/week): recovery_logs keyed by ISO week (e.g. 2026-W34). GET returns this_week_done, this_week_total, weeks_completed, weekly streak, recent[8], target_per_week=1. POST /api/member/recovery/log {entries:{key:minutes}, notes, week?}.
- Parent email (on request): POST /api/member/parent-email {email?} — uses provided email or guardian/emergency/guardian_id on file; 400 if none; sends HYPERFIT360-branded progress summary via Emergent email. Verified send to delivered@resend.dev.
### Frontend
- Member tabs restructured → Home · Programs · Progress · Assistant · Coach (chat). train/health/nutrition/recovery/partners/twelve-week/pt/checkin/profile are href:null routes.
- New: (member)/programs.tsx (hub: 12 Week, PT, Class Progression, HYROX, Recovery, Nutrition, Partners), (member)/twelve-week.tsx (enrol CTA + stage stepper + progress bar + parent-email modal), (member)/assistant.tsx (AI chat w/ suggestions + thinking indicator), (member)/pt.tsx (PT info + CTAs). recovery.tsx rewritten weekly. train.tsx = "Class Progression" (back button, HYROX card removed). health.tsx now unused (href:null).
- Verified by main agent (curl + screenshots): 12-week stages, recovery weekly log, AI assistant personalized reply, parent email send, coach queue count=2 (12wk-only). Screenshots: 12-week journey + AI assistant reply render correctly.
### NEEDS testing agent: all above endpoints + RBAC + frontend flows + regression (login/unlock/HYROX/report/coach/admin).

## Feature: Health hub — Recovery tracking + Partners drop box (Aug 2026)
- Member "Nutrition" tab replaced by a "Health" hub tab (app/(member)/health.tsx) with 3 cards → Nutrition, Recovery, Partners. nutrition/recovery/partners are href:null tab screens (routable, not in tab bar). Member tabs now: Home · Train · Progress · Health · Chat.
- Recovery (content.py RECOVERY_MODALITIES: cold_bath, hot_bath, sauna, recovery_boots): GET /api/member/recovery (modalities+minutes, today_total, week_totals, week_total, streak, recent[7]); POST /api/member/recovery/log {entries:{key:minutes}, date?} upserts per date. Frontend recovery.tsx: per-modality +/- stepper (step 3 min), week total + streak, recent sessions, Save.
- Partners (content.py PARTNERS: osteo, nutrition_warehouse, health_fitness placeholder): GET /api/member/partners. Frontend partners.tsx directory cards (name/category/blurb/"Details coming soon"). Full partner details to be provided by user later.
- Verified by main agent: recovery GET/LOG curl (today_total 53, streak 1), partners GET (3 partners), recovery screen screenshot renders correctly.

## Feature: Forgot / Reset Password (6-digit code via Emergent email) + HYPERFIT360 rebrand (Aug 2026)
- Email: Emergent-managed Resend proxy. New /app/backend/email_service.py (playbook gate _assert_safe_email + send_email + reset_code_email template). Env added: EMERGENT_EMAIL_KEY, EMAIL_FROM_NAME=HYPERFIT360. requirements: httpx>=0.27.0.
- Backend endpoints:
  - POST /api/auth/forgot-password {email} — always returns generic message (no email enumeration); if user exists, generates 6-digit code, stores bcrypt-hashed in db.password_resets with 15-min expiry + attempts=0, emails code.
  - POST /api/auth/reset-password {email, code, new_password(min6)} — validates expiry, max 5 attempts (429), verify_password on code; on success updates user hashed_password, deletes reset doc, audits.
- Frontend:
  - /forgot-password screen (app/forgot-password.tsx): step 1 email -> step 2 code + new pw + confirm -> done. Resend code link.
  - Login: "Forgot your password?" link (testID go-forgot). AuthGate treats forgot-password as an auth route.
- Rebrand HyperFit Mitcham -> HYPERFIT360: Logo component (HYPER + FIT outline + 360 in cyan), app.json name, login/register/unlock/report copy, public report HTML brand+title+footer, AI coach system prompt.
- Verified by main agent (curl): email proxy send OK (id returned), forgot generic response, reset wrong-code 400+attempts, happy path updates password + login works, password restored for demo. Frontend screenshot: forgot flow reaches code step, HYPERFIT360 logo renders.

 — membership removed, access codes, HYROX, nutrition, chat

### Backend (server.py, content.py, seed.py v6)
- REMOVED membership dependency: onboarding.pathway now optional; _member_summary/_report_data use program name (not plan); retention dropped trial_conversion & coached_clients metrics. (Legacy /admin/plans endpoints left dormant, not surfaced.)
- Access codes (admin-only): POST/GET/DELETE /api/admin/access-codes; POST /api/access/redeem {code}. Types: "app" (sets user.app_unlocked) and "program" (adds to user.unlocked_programs). New registrations start app_unlocked=false. public_user now returns app_unlocked + unlocked_programs. Demo codes: HYPER-2026 (app), HYROX-GO (program). GET /api/admin/programs lists programs for code generation.
- HYROX: GET /api/member/hyrox?week=N (15 stations, target time = 180+(week-1)*10s → Wk1 3:00, Wk12 4:50, prev-week values), POST /api/member/hyrox/log {week, entries:[{n,value}]}, GET /api/member/hyrox/progress (per-station start→latest + %). Program prog_hyrox open to all. Seed adds Sam HYROX logs wk1-3.
- Nutrition: GET /api/member/nutrition (accordion sections + daily habit checklist + streak), POST /api/member/nutrition/habit {habit_key, done, date?}.
- Chat (coach↔member direct): GET/POST /api/member/chat; GET /api/coach/chat/threads; GET/POST /api/coach/chat/{member_id}. Polling-based. Seed adds Ella↔Sam thread.

### Frontend
- AuthGate (_layout.tsx): members with !app_unlocked → /unlock (gate on top of login). New stack routes: unlock, hyrox, coach-chat/[id].
- /unlock: QR scan (expo-camera, permission-handled) OR manual entry; web falls back to manual.
- Member tabs: Home · Train · Progress · Nutrition · Chat (checkin+profile hidden via href:null; profile via Home avatar).
- New screens: (member)/nutrition.tsx, (member)/chat.tsx, hyrox.tsx (log + progress tabs), (coach)/chat.tsx (thread list), coach-chat/[id].tsx. Shared src/chat.tsx ChatThread (polling, optimistic send).
- Train: HYROX card → /hyrox. Onboarding: pathway step removed (4 steps). Profile: membership card removed. Admin (Reports): plans replaced with Access Codes (generate app/program, QR display via react-native-qrcode-svg, copy, deactivate).

### Verified by main agent (curl + screenshots)
- Access code redeem flow (register→locked→redeem app→unlocked→redeem program), HYROX API (target times, progress), nutrition API, chat API, admin programs/codes endpoints.
- Screenshots: login, member home (new tabs + avatar), nutrition (habits+accordion), HYROX (station tracking boxes, Week 4 target 3:30).

### NEEDS TESTING (testing agent)
- Backend: all new endpoints + RBAC (coach only own athletes in chat; admin-only code gen; member gate).
- Frontend flows: unlock (manual entry — camera N/A on web), HYROX log+save+progress, nutrition habit toggle+streak, member chat send, coach chat thread→send, admin generate code+QR.

## Feature: Shareable Week 1 → Week 12 Progress Report (added June 2026)
- Backend (server.py):
  - GET /api/member/report — member's own report (tests comparison, key lift start→best, stats, share_token)
  - GET /api/coach/member/{id}/report — coach/admin (coach must own athlete)
  - POST /api/report/share — body {member_id?: str}; members share own, staff share for athletes; returns {token}; stores privacy-trimmed snapshot (first name only, wellbeing-category tests excluded) in db.shared_reports
  - GET /api/share/report/{token} — PUBLIC (no auth) branded HTML page; 404 HTML for bad token
- Seed v4: added assess_ava_w12, assess_sam_w1, assess_sam_w12 (member@hyperfit.com.au now has full W1→W12 data)
- Frontend:
  - /report screen (app/report.tsx) — hero card, tests, lifts, stats, Share bar (native Share; web = navigator.share/clipboard + visible link fallback, testID report-share-url)
  - Member Progress tab: "open-report-card" navigates to /report
  - Coach member detail: "open-member-report" button → /report?memberId=...
- Verified by main agent: member report API, share token creation, public HTML renders (screenshot), in-app report screen renders (screenshot)


## Feature: Class types + Heart rate + 2-machine pods + 12-week weekly recovery + Nutrition Warehouse partner + Coach-PT assistant reprompt (Aug 2026)
### Backend (server.py, content.py, seed.py)
- content.py: CLASS_TYPES (engine, hybrid, strength, hyrox, boxing) + CLASS_SESSION_DEFS (pods with optional 2-machine spots). All pods 3 sets x 10 reps. Added PARTNERS entry nutrition_warehouse (filter nutrition, Visit website -> ringwood page).
- seed.py: NON-DESTRUCTIVE ensure_classes() (called at startup after seed()) upserts class programs (prog_engine/hybrid/boxing), class sessions + exercises; adds 2-machine spots to Strength Leg Press (sess_lower) & Lat Pulldown (sess_upper). Does NOT touch users/logs. SEED_VERSION unchanged (8) so real accounts preserved.
- Models: SetEntry.machine (str|None); WorkoutLogIn.avg_bpm/max_bpm (int|None). log_workout id now log_{uid}_{session_id}_{week} (per-session, no day collisions) and stores avg_bpm/max_bpm.
- New endpoints: GET /api/member/classes (classes[] + pathways[]), GET /api/member/classes/{key} (sessions w/ next_week, logged_weeks, machine_pods count). GET/POST /api/member/twelve-week/recovery (weekly readiness, stored in recovery_weekly by member+week).
- Assistant reprompt: system message = "COACH H360" high-performing S&C coach & PT running a weekly check-in (review week, on-track assessment, target macros, exercise focus, accountability questions). Youth-safe branch when role==youth_athlete. Plain-text style + APD/coach safety retained.
### Frontend
- programs.tsx = Classes hub (GET /member/classes): class cards (accent tile/logo fallback via src/class-logos.ts) + Coaching pathways (12-week, PT). Routes: hyrox->/hyrox, others->/(member)/class-detail?key=.
- New (member)/class-detail.tsx: class sessions list w/ next_week + 2-machine badges -> /session/{id}?week=next_week.
- session/[id].tsx: renders per-machine set groups for 2-machine pods (each set carries machine label), plus Heart rate card (Avg/Max BPM steppers). Save sends machine + avg_bpm/max_bpm.
- twelve-week.tsx: "Weekly recovery check" card + modal (sleep hrs, energy/soreness/stress/mood 1-5, activity chips, notes) -> POST /member/twelve-week/recovery.
- partners.tsx: added nutriwarehouse logo (assets/images/partner-nutriwarehouse.png).
### Verified by main agent (curl + screenshots)
- /member/classes + /member/classes/engine return correct data; workout-log with machines + HR persists and reloads (avg 142/max 178, machine labels); 12wk recovery GET; screenshots: Classes hub, Engine detail (2x 2-MACHINE badges), session with Machine 1/Machine 2 groups + Heart rate card, weekly recovery modal.
- Data safety: created+deleted isolated qa_member for UI test; 3 real user accounts preserved (no wipe).
### NEEDS testing agent
- Backend: GET /member/classes, GET /member/classes/{key} (incl 404 bad key), POST /member/workout-log (machine sets + avg/max bpm + per-session id, previous-performance across weeks), GET/POST /member/twelve-week/recovery, POST /member/assistant (coach-PT weekly check-in, plain text), GET /member/partners (nutrition_warehouse present). Regression: login/unlock, strength session, HYROX, report.
- Frontend: Classes hub -> class-detail -> session logging (2-machine + HR) save; 12-week weekly recovery modal save.
- Test member creation: run `python /app/backend/qa_member.py` (qa_member@hyperfit.com.au / Qa1234#pass, app_unlocked, twelve_week_enrolled) then DELETE it after testing to preserve the 3 real accounts.
