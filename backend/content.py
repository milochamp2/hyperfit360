"""Static program & nutrition content for HyperFit Mitcham."""

# ---- HYROX 15-station simulation ----------------------------------------
# Week 1 = 3:00 at every station, +10s each week, Week 12 = 4:50.
HYROX_STATIONS = [
    {"n": 1, "name": "Run 1", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 2, "name": "Ski Erg", "type": "distance", "unit": "m", "track": "Distance in metres", "weight": None},
    {"n": 3, "name": "Run 2", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 4, "name": "Row Erg", "type": "distance", "unit": "m", "track": "Distance in metres", "weight": None},
    {"n": 5, "name": "Run 3", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 6, "name": "Sled Push & Pull", "type": "distance", "unit": "m", "track": "Total distance in metres", "weight": "100kg"},
    {"n": 7, "name": "Run 4", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 8, "name": "Sandbag Lunges", "type": "distance", "unit": "m", "track": "Distance in metres", "weight": "20kg"},
    {"n": 9, "name": "Run 5", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 10, "name": "Burpee Broad Jumps", "type": "reps", "unit": "reps", "track": "Total repetitions", "weight": None},
    {"n": 11, "name": "Run 6", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 12, "name": "Farmers Carry", "type": "distance", "unit": "m", "track": "Distance in metres", "weight": "Men 24kg · Women 16kg each hand"},
    {"n": 13, "name": "Run 7", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 14, "name": "Wall Balls", "type": "reps", "unit": "reps", "track": "Total repetitions", "weight": "Men 6kg · Women 4kg"},
    {"n": 15, "name": "Run 8", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
]


def hyrox_target_seconds(week: int) -> int:
    w = max(1, min(12, int(week)))
    return 180 + (w - 1) * 10


def fmt_mmss(sec: int) -> str:
    return f"{sec // 60}:{sec % 60:02d}"


# ---- Nutrition & healthy-habit guidance ---------------------------------
NUTRITION_SECTIONS = [
    {"key": "meals", "title": "Daily Meal Structure", "icon": "restaurant-outline", "items": [
        "Breakfast: protein + slow carbs (eggs + oats, or yoghurt + fruit + granola).",
        "Lunch: palm of protein, fist of carbs, two fists of veg.",
        "Dinner: protein + veg-forward plate, carbs sized to today's training.",
        "1–2 snacks: fruit, nuts, yoghurt or a protein shake around training.",
    ]},
    {"key": "portions", "title": "Portion Guidance", "icon": "resize-outline", "items": [
        "Protein: 1 palm (women) / 2 palms (men) per meal.",
        "Carbs: 1 cupped hand (women) / 2 (men) — more on training days.",
        "Veg: 1–2 fists every main meal.",
        "Fats: 1 thumb (women) / 2 thumbs (men) per meal.",
    ]},
    {"key": "hydration", "title": "Hydration", "icon": "water-outline", "items": [
        "Aim for 2–3L water across the day.",
        "500ml on waking, a bottle around training.",
        "Add electrolytes on hot days or long sessions.",
        "Use urine colour as a simple guide — pale straw is the target.",
    ]},
    {"key": "habits", "title": "Healthy Habits", "icon": "leaf-outline", "items": [
        "Build meals around whole foods most of the time.",
        "Eat protein first at each meal to stay full.",
        "Prep 2–3 meals ahead so busy days don't derail you.",
        "Consistency beats perfection — aim for better, not flawless.",
    ]},
]

DAILY_HABITS = [
    {"key": "protein", "label": "Protein with every meal"},
    {"key": "veg", "label": "2+ servings of vegetables"},
    {"key": "water", "label": "2–3L of water"},
    {"key": "whole", "label": "Mostly whole foods"},
    {"key": "sleep", "label": "7–8 hours sleep"},
]

NUTRITION_DISCLAIMER = (
    "General healthy-eating guidance only — not clinical nutrition advice. "
    "For medical conditions, allergies or tailored plans, speak with an appropriately qualified practitioner."
)


# ---- Nutrition plan catalog (goal -> style -> calorie level) -------------
CALORIE_LEVELS = [1500, 1700, 1900, 2100, 2300, 2500, 2700, 3000]

# Members can also type their own daily target. Bounded on purpose:
#  - 1200 is the conventional floor for self-directed intake; below that belongs
#    under medical supervision, not in an app.
#  - rounded to 50 so the generated-plan cache stays small and because calorie
#    precision finer than that is meaningless anyway.
CALORIE_MIN = 1200
CALORIE_MAX = 4000
CALORIE_STEP = 50


def normalise_calories(value) -> int:
    """Clamp and round a member-entered calorie target. Raises ValueError if not a number."""
    n = int(round(float(value) / CALORIE_STEP) * CALORIE_STEP)
    return max(CALORIE_MIN, min(CALORIE_MAX, n))


def calories_in_range(value) -> bool:
    try:
        return CALORIE_MIN <= float(value) <= CALORIE_MAX
    except (TypeError, ValueError):
        return False

# split = [protein%, carb%, fat%] of total calories
NUTRITION_GOALS = [
    {"key": "fat_loss", "name": "Fat Loss", "icon": "flame-outline", "blurb": "Lose body fat while keeping strength.", "plans": [
        {"key": "balanced_fat_loss", "name": "Balanced Fat Loss", "split": [0.40, 0.35, 0.25], "diet": "omnivore", "note": "controlled calorie deficit",
         "points": ["High-protein, balanced meals", "Moderate carbohydrates", "Controlled calorie deficit"]},
        {"key": "low_carb_fat_loss", "name": "Low-Carb Fat Loss", "split": [0.40, 0.20, 0.40], "diet": "low-carb omnivore", "note": "reduced carbohydrate",
         "points": ["High protein", "Reduced carbohydrates", "Higher healthy fats"]},
        {"key": "performance_fat_loss", "name": "Performance Fat Loss", "split": [0.35, 0.40, 0.25], "diet": "omnivore", "note": "deficit with carbs around workouts",
         "points": ["Calorie deficit while supporting training", "More carbohydrates around workouts", "High protein for muscle retention"]},
    ]},
    {"key": "muscle_gain", "name": "Muscle Gain", "icon": "barbell-outline", "blurb": "Build lean muscle in a surplus.", "plans": [
        {"key": "lean_muscle", "name": "Lean Muscle Gain", "split": [0.35, 0.40, 0.25], "diet": "omnivore", "note": "small calorie surplus",
         "points": ["Small calorie surplus", "High protein", "Controlled weight gain"]},
        {"key": "max_muscle", "name": "Maximum Muscle Gain", "split": [0.30, 0.50, 0.20], "diet": "omnivore", "note": "larger calorie surplus",
         "points": ["Larger calorie surplus", "High carbohydrates", "Designed for hard trainers"]},
        {"key": "plant_muscle", "name": "Plant-Based Muscle Gain", "split": [0.25, 0.50, 0.25], "diet": "plant-based (vegan)", "note": "higher-calorie, fully plant-based",
         "points": ["Plant-based protein sources", "Higher-calorie meals", "Balanced carbohydrates and fats"]},
    ]},
    {"key": "hyrox", "name": "HYROX Performance", "icon": "stopwatch-outline", "blurb": "Fuel HYROX training and racing.", "plans": [
        {"key": "hyrox_training", "name": "HYROX Training Plan", "split": [0.30, 0.50, 0.20], "diet": "omnivore", "note": "high carb, pre/post-workout meals",
         "points": ["High carbohydrates for training", "High protein for recovery", "Pre-workout and post-workout meals"]},
        {"key": "hyrox_fat_loss", "name": "HYROX Fat Loss Plan", "split": [0.35, 0.40, 0.25], "diet": "omnivore", "note": "deficit, carbs timed around training",
         "points": ["Supports HYROX performance while reducing body fat", "Carbohydrates timed around training", "High protein"]},
        {"key": "hyrox_race", "name": "HYROX Race Preparation Plan", "split": [0.25, 0.55, 0.20], "diet": "omnivore", "note": "carb-loading + race-day fuelling & electrolytes",
         "points": ["Higher carbohydrates before race day", "Hydration and electrolyte guidance", "Race-day meal and fuelling strategy"]},
    ]},
    {"key": "general", "name": "General Health & Energy", "icon": "leaf-outline", "blurb": "Sustainable everyday eating.", "plans": [
        {"key": "balanced_everyday", "name": "Balanced Everyday Nutrition", "split": [0.30, 0.40, 0.30], "diet": "omnivore", "note": "balanced maintenance",
         "points": ["Balanced protein, carbohydrates and fats", "Simple meals", "Sustainable everyday eating"]},
        {"key": "high_energy", "name": "High-Energy Lifestyle Plan", "split": [0.25, 0.50, 0.25], "diet": "omnivore", "note": "active lifestyle, frequent meals",
         "points": ["Designed for active members", "Regular meals and snacks", "Supports energy and recovery"]},
        {"key": "vegetarian_health", "name": "Vegetarian Health Plan", "split": [0.25, 0.50, 0.25], "diet": "vegetarian", "note": "vegetarian, high fibre",
         "points": ["Vegetarian protein sources", "Balanced meals", "Focus on fibre and whole foods"]},
    ]},
]


def macro_targets(calories: int, split):
    p, c, f = split
    return {"calories": calories, "protein_g": round(calories * p / 4),
            "carbs_g": round(calories * c / 4), "fat_g": round(calories * f / 9)}


def find_nutrition_plan(plan_key: str):
    for g in NUTRITION_GOALS:
        for p in g["plans"]:
            if p["key"] == plan_key:
                return g, p
    return None, None


NUTRITION_PLAN_DISCLAIMER = (
    "Draft plan — general guidance only. All HYPERFIT360 nutrition plans are pending review by an "
    "Accredited Practising Dietitian (APD) before release, and are not a substitute for personalised "
    "medical or dietetic advice. Check ingredients for any allergies."
)


# ---- Recovery tracking --------------------------------------------------
# Members log time spent (minutes) on each modality. Cold/Hot bath run a 3x rotation.
RECOVERY_MODALITIES = [
    {"key": "cold_bath", "name": "Cold Bath", "icon": "snow-outline", "hint": "3× rotation", "accent": "#38BDF8"},
    {"key": "hot_bath", "name": "Hot Bath", "icon": "flame-outline", "hint": "3× rotation", "accent": "#FB923C"},
    {"key": "sauna", "name": "Sauna", "icon": "bonfire-outline", "hint": "Time in sauna", "accent": "#F87171"},
    {"key": "recovery_boots", "name": "Recovery Boots", "icon": "walk-outline", "hint": "Compression", "accent": "#22E4E4"},
]


# ---- Partners drop box --------------------------------------------------
# Directory of HYPERFIT360 partners. Detailed info/links to be provided later.
# ---- Recovery daily readiness -------------------------------------------
# Members mark each round done + log the time spent. `target` = number of rounds.
# `temp_c` marks the activities where temperature is part of the dose. Ranges are
# sanity bounds, not targets - they stop a typo (a 5 degree sauna) being stored,
# while still allowing whatever the tub is actually set to on the day.
RECOVERY_ACTIVITIES = [
    {"key": "recovery_boots", "name": "Recovery Boots", "icon": "walk-outline", "accent": "#22E4E4", "target": 1},
    {"key": "hot_plunge", "name": "Hot Plunge", "icon": "flame-outline", "accent": "#FB923C", "target": 3,
     "temp_c": True, "temp_range": [30, 45], "temp_hint": "38-40 C"},
    {"key": "cold_plunge", "name": "Cold Plunge", "icon": "snow-outline", "accent": "#38BDF8", "target": 3,
     "temp_c": True, "temp_range": [0, 20], "temp_hint": "8-12 C"},
    {"key": "sauna", "name": "Sauna", "icon": "bonfire-outline", "accent": "#F87171", "target": 1,
     "temp_c": True, "temp_range": [40, 120], "temp_hint": "70-90 C"},
]

READINESS_KEYS = ("sleep_hours", "energy", "soreness", "stress", "mood")


def compute_readiness(m: dict):
    """Readiness 0-100 from sleep_hours + energy/soreness/stress/mood (1-5)."""
    if not m:
        return None
    have = [m.get(k) for k in READINESS_KEYS if m.get(k) is not None]
    if not have:
        return None
    sleep = min((m.get("sleep_hours") or 0) / 8.0, 1.0) * 100
    energy = (m.get("energy") or 0) / 5 * 100
    mood = (m.get("mood") or 0) / 5 * 100
    soreness = (6 - (m.get("soreness") or 3)) / 5 * 100  # lower soreness = better
    stress = (6 - (m.get("stress") or 3)) / 5 * 100       # lower stress = better
    vals = [sleep, energy, mood, soreness, stress]
    return round(sum(vals) / len(vals))


def readiness_band(score):
    if score is None:
        return "—"
    if score >= 80:
        return "Great"
    if score >= 65:
        return "Good"
    if score >= 45:
        return "Fair"
    return "Low"


# ---- Meal slots for daily nutrition logging ----------------------------
MEAL_SLOTS = [
    {"key": "breakfast", "name": "Breakfast", "icon": "cafe-outline"},
    {"key": "lunch", "name": "Lunch", "icon": "restaurant-outline"},
    {"key": "dinner", "name": "Dinner", "icon": "moon-outline"},
    {"key": "snacks", "name": "Snacks", "icon": "nutrition-outline"},
]


# ---- Partners drop box --------------------------------------------------
# Trusted HYPERFIT360 partners with real details/links.
PARTNERS = [
    {"id": "hyform", "name": "HY-FORM", "category": "Supplements & Hydration", "filter": "nutrition",
     "offer": "5g creatine + electrolytes · one sachet",
     "blurb": "HY-FORM is a clinically dosed creatine and electrolyte formula in a single sachet — 5g "
              "creatine monohydrate paired with electrolytes, in Citrus or Berry. All natural ingredients, "
              "no sugar, no mixing multiple products, no guesswork on dosing. Built for hybrid performers "
              "training across running, triathlon, CrossFit and functional fitness.",
     "logo": "hyform", "accent": "#D4E815", "action": "Visit website", "link": "https://hyform.com.au/"},
    {"id": "kaila_osteo", "name": "Dr. Kaila Swindell Osteo", "category": "Osteopathy & Rehab", "filter": "osteo",
     "offer": "Hands-on osteo, exercise & rehab",
     "blurb": "Dr Kaila Swindell is an Osteopath passionate about helping people move better, feel stronger "
              "and get back to doing what they love. With a background in competitive netball and a strong "
              "interest in exercise and rehabilitation, she takes an active, personalised, hands-on approach "
              "— combined with exercise and practical advice to help you move confidently and manage your "
              "body long-term.",
     "logo": "kaila", "accent": "#22E4E4", "action": "Book appointment",
     "link": "https://athlete-injury-management.cliniko.com/bookings#service"},
    {"id": "adrian_addamo", "name": "Adrian Addamo", "category": "Holistic Performance Coach", "filter": "coaching",
     "offer": "Complimentary 30-minute Capacity Call",
     "blurb": "Physical health is only one part of sustainable performance. Your mental focus, emotional "
              "fitness, self-leadership and energy all influence how you perform at work, lead others and "
              "show up at home. Adrian helps business owners, leaders and individuals expand their capacity "
              "to manage pressure, make better decisions and perform at a high level — without sacrificing "
              "their health, relationships or themselves. Whether you want personal coaching or support to "
              "strengthen your team, book a complimentary 30-minute Capacity Call to explore what's right for you.",
     "logo": "adrian", "accent": "#A78BFA", "action": "Book Your Capacity Call",
     "link": "https://www.adrianaddamo.com/connect"},
    {"id": "nutrition_warehouse", "name": "Nutrition Warehouse Ringwood", "category": "Supplements & Health", "filter": "nutrition",
     "offer": "Sports nutrition, vitamins & supplements",
     "blurb": "Nutrition Warehouse is one of Australia's largest sports nutrition retailers with a local store "
              "right here in Ringwood. Grab your protein, creatine, pre-workout, vitamins and recovery essentials "
              "in-store or online with Click & Collect. Friendly staff can help you match the right products to "
              "your HYPERFIT360 goals.",
     "logo": "nutriwarehouse", "accent": "#F59E0B", "action": "Visit website",
     "link": "https://www.nutritionwarehouse.com.au/pages/ringwood-vitamins-and-supplements"},
]

PARTNER_FILTERS = ["all", "osteo", "nutrition", "coaching"]


# ---- Business info shown on the member Home page -------------------------
# Sourced from hyperfit.com.au. Kept server-side on purpose: hours, phone and
# service copy change, and a backend edit takes effect immediately whereas
# frontend copy needs a new app build and store review.
GYM_INFO = {
    "name": "HYPERFIT360",
    "tagline": "Train Different",
    "sub_tagline": "Self. Care. Club.",
    "positioning": "Mitcham's premier all-in-one functional training hub — "
                   "built for performance, recovery and results.",
    "address": "3/636 Whitehorse Road, Mitcham VIC 3132",
    "maps_query": "3/636 Whitehorse Road, Mitcham VIC 3132",
    "phone": "+61421327425",
    "phone_display": "0421 327 425",
    "email": "admin@hyperfit.com.au",
    # The gym WhatsApp members message their coach on. E.164, no spaces or +.
    "whatsapp": "61409732117",
    "whatsapp_display": "0409 732 117",
    "hours": [
        {"label": "Gym · ground floor", "value": "Open 24/7", "always": True},
        {"label": "Boxing · The Hyper Chamber", "value": "5:00am – 9:00pm"},
        {"label": "Recovery Hub", "value": "5:00am – 9:00pm"},
    ],
}

# The Home page opener: who HYPERFIT360 is, then the programs we run. Written
# rather than listed, and served from here so the copy can be reworded without
# an app store release. Hybrid and Boxing are classes, not programs, so they're
# described under `facilities` instead of sitting in the program list.
HOME_WELCOME = {
    "heading": "Welcome to HYPERFIT360",
    "intro": "We're Mitcham's all-in-one functional training hub — a gym built around coaching rather "
             "than just equipment. Ground-floor access twenty-four hours a day, a dedicated sprint track, "
             "a full strength floor, a HYROX rig, a boxing chamber and a private recovery hub, all under "
             "one roof. Whatever you're training for, there's a program behind it and a coach who knows "
             "your name.",
    "programs_lead": "The programs we run",
    "programs": [
        {"key": "strength", "title": "Strength", "icon": "barbell", "accent": "#60A5FA",
         "desc": "Upper and lower body blocks on a five-week progression, logged set by set. Seven pods a "
                 "session on a timed rotation, so the weight goes up as you do and the app remembers "
                 "exactly where you got to. Best if you want to get measurably stronger and see it in "
                 "the numbers."},
        {"key": "hyrox", "title": "HYROX", "icon": "stopwatch", "accent": "#A3E635",
         "desc": "The full 15-station race simulation at competition weights — eight runs interleaved "
                 "with ski, row, sled, sandbag lunges, burpee broad jumps, farmers carry and wall balls. "
                 "A 12-week progression with a target time on every week. Best if you're racing, or you "
                 "want the engine of someone who does."},
        {"key": "twelve", "title": "12-Week Program", "icon": "ribbon", "accent": "#A78BFA",
         "desc": "A fully coached journey of six sessions a week across strength, running and endurance, "
                 "with check-ins from your coach the whole way through. Finishes with a Week 1 to Week 12 "
                 "report showing exactly what changed. Best if you want structure and someone holding you "
                 "to it."},
        {"key": "pt", "title": "Personal Training", "icon": "person", "accent": "#34D399",
         "desc": "One-on-one coaching with a program built around you and nobody else — strength, fat "
                 "loss, rehab or sport-specific performance. Your coach adjusts the plan as you progress "
                 "and keeps you accountable between sessions. Best if you're working around an injury, a "
                 "deadline, or a goal that's yours alone."},
    ],
    "facilities_lead": "Also included",
    "facilities": "Your membership also covers 24/7 open gym access on the ground floor, coach-led boxing "
                  "classes in The Hyper Chamber, and the Recovery Hub — hot and cold baths plus an "
                  "infrared sauna in a private room for up to four people.",
}


# ---- Class types (pod/station tracked classes) --------------------------
# Each class is tracked like Strength: pods with 3 working sets x 10 reps by default.
# A pod can have 2 machines -> the member logs a separate set-group per machine.
CLASS_TYPES = [
    {"key": "strength", "title": "Strength", "tag": "Upper & Lower", "logo": "strength", "accent": "#60A5FA",
     "icon": "barbell-outline", "blurb": "Upper & lower strength progression.",
     "sessions": ["sess_upper", "sess_lower"]},
    {"key": "hyrox", "title": "HYROX", "tag": "12-Week Simulation", "logo": "hyrox", "accent": "#A3E635",
     "icon": "stopwatch-outline", "blurb": "15-station HYROX race simulation.",
     "route": "/hyrox", "sessions": []},
]

# session_id -> (title, focus, category, pods[])  where pod = (ex_id, name, machines)
CLASS_SESSION_DEFS = {
    "sess_hybrid_a": ("Hybrid · Push/Pull + Engine", "Strength paired with cardio", "hybrid", [
        ("ex_hyb_squat", "Back Squat", 1), ("ex_hyb_row", "Row Erg", 2),
        ("ex_hyb_bench", "Bench Press", 1), ("ex_hyb_assault", "Assault Bike", 2),
        ("ex_hyb_pullup", "Pull-Ups", 1), ("ex_hyb_kbswing", "Kettlebell Swing", 1)]),
    "sess_hybrid_b": ("Hybrid · Full Body", "Full-body strength + engine", "hybrid", [
        ("ex_hyb_dead", "Deadlift", 1), ("ex_hyb_ski", "Ski Erg", 1),
        ("ex_hyb_ohp", "Overhead Press", 1), ("ex_hyb_bikeerg", "Bike Erg", 1),
        ("ex_hyb_lunge", "Walking Lunge", 1), ("ex_hyb_wallball", "Wall Balls", 1)]),
}

# Per-session logo keys. Mapped to images in frontend/src/class-logos.ts.
SESSION_LOGOS = {}



# ---- 12-Week Performance Program -----------------------------------------
# 6 sessions per week: 2 Strength (reuse Upper/Lower pods), 2 Running, 2 Endurance.
# Running & Endurance are tracked via session metrics (MEPs / Effort / Duration / KCal + notes),
# so they carry no pods.
TWELVE_WEEK_ID = "prog_12wk"
TWELVE_WEEK_SCHEDULE = [
    {"day": "monday", "session_id": "sess_upper"},
    {"day": "tuesday", "session_id": "sess_12_run_1"},
    {"day": "wednesday", "session_id": "sess_12_end_1"},
    {"day": "thursday", "session_id": "sess_lower"},
    {"day": "friday", "session_id": "sess_12_run_2"},
    {"day": "saturday", "session_id": "sess_12_end_2"},
]

# id -> (day, title, focus, category)  — pods are empty (metrics-based logging)
TWELVE_WEEK_SESSIONS = {
    "sess_12_run_1": ("tuesday", "Running · Tempo", "Steady tempo run", "running"),
    "sess_12_run_2": ("friday", "Running · Intervals", "Interval speed work", "running"),
    "sess_12_end_1": ("wednesday", "Endurance · Long", "Long steady endurance", "endurance"),
    "sess_12_end_2": ("saturday", "Endurance · Mixed", "Mixed-modal endurance", "endurance"),
}

# ---- Strength Lab · Lower Body (5-week block) ----------------------------
# Overall: 5-week strength block, 5 min/station, 30s change-over, 3 working sets, 8 reps/set.
LOWER_BODY_SESSION = {
    "id": "sess_lower", "program_id": "prog_8wk", "day": "tuesday", "title": "Lower Body",
    "focus": "5-Week Lower Body Strength Block",
    "block": {"weeks": 5, "station_minutes": 5, "changeover_sec": 30, "sets": 3, "reps": 8},
    "pods": [
        {"pod": 1, "exercise_id": "ex_trapbar_dl", "exercise_name": "Trap Bar Deadlifts",
         "sets": 3, "reps": "8", "tempo": "2-0-1", "rest_sec": 30, "target_rpe": 8,
         "notes": "Run tall with a slight forward lean.\nLand softly under your hips and maintain a steady pace."},
        {"pod": 2, "exercise_id": "ex_hipthrust", "exercise_name": "Barbell Hip Thrust",
         "sets": 3, "reps": "8", "tempo": "2-1-1", "rest_sec": 30, "target_rpe": 8,
         "notes": "Drive through your heels.\nSqueeze your glutes for 2 seconds at the top."},
        {"pod": 3, "exercise_id": "ex_split", "exercise_name": "Bulgarian Split Squats",
         "sets": 3, "reps": "8", "tempo": "3-0-1", "rest_sec": 30, "target_rpe": 8,
         "notes": "8 reps each leg.\nStay tall through your torso.\nControl the lowering phase."},
        {"pod": 4, "exercise_id": "ex_goblet_sq", "exercise_name": "Heel-Elevated Goblet Squats",
         "sets": 3, "reps": "8", "tempo": "3-0-1", "rest_sec": 30, "target_rpe": 8,
         "notes": "Keep your chest tall and the kettlebell close to your body.\nDrive your knees over your toes and push through your heels to stand."},
        {"pod": 5, "exercise_id": "ex_legpress_ham", "exercise_name": "Leg Press & Hamstring Curl",
         "sets": 3, "reps": "8", "tempo": "2-0-1", "rest_sec": 30, "target_rpe": 8,
         "machines": ["Leg Press", "Hamstring Curl"],
         "notes": "8 leg press + 8 hamstring curls per set.\nDrive through your heels on the leg press.\nControl every rep — avoid locking out."},
        {"pod": 6, "exercise_id": "ex_calf", "exercise_name": "Standing Calf Raises",
         "sets": 3, "reps": "8", "tempo": "2-1-2", "rest_sec": 30, "target_rpe": 8,
         "notes": "Pause for 2 seconds at the top.\nLower slowly to a full stretch."},
        {"pod": 7, "exercise_id": "ex_core_lower", "exercise_name": "Core",
         "sets": 3, "reps": "30s", "tempo": "—", "rest_sec": 30, "target_rpe": 7,
         "machines": ["Bicycle Abs", "Russian Twists"],
         "notes": "30 sec ON / 30 sec OFF.\n3 rounds of each exercise."},
    ],
}

# ---- Strength Lab · Upper Body (5-week block) ----------------------------
# Overall: 5-week progression, 7 pods, 3 working sets, 5 min/pod, 8 reps/set.
UPPER_BODY_SESSION = {
    "id": "sess_upper", "program_id": "prog_8wk", "day": "thursday", "title": "Upper Body",
    "focus": "5-Week Upper Body Strength Block",
    "block": {"weeks": 5, "station_minutes": 5, "changeover_sec": 30, "sets": 3, "reps": 8},
    "pods": [
        {"pod": 1, "exercise_id": "ex_bb_row", "exercise_name": "Bent Over Barbell Row",
         "sets": 3, "reps": "8", "tempo": "2-0-1", "rest_sec": 30, "target_rpe": 8,
         "notes": "Pull elbows towards your hips.\nKeep your chest up and spine neutral."},
        {"pod": 2, "exercise_id": "ex_incline_bench", "exercise_name": "Incline Barbell Bench Press",
         "sets": 3, "reps": "8", "tempo": "2-1-1", "rest_sec": 30, "target_rpe": 8,
         "notes": "Control the bar to the upper chest.\nDrive through your feet and press straight up."},
        {"pod": 3, "exercise_id": "ex_pecfly_pulldown", "exercise_name": "Chest Pec Fly + Lat Pulldown (Superset)",
         "sets": 3, "reps": "8", "tempo": "2-0-1", "rest_sec": 30, "target_rpe": 8,
         "machines": ["Chest Pec Fly", "Lat Pulldown"],
         "notes": "8 pec fly + 8 lat pulldown reps per set.\nSqueeze the chest on every rep.\nPull elbows down with control."},
        {"pod": 4, "exercise_id": "ex_arnold", "exercise_name": "Arnold Press",
         "sets": 3, "reps": "8", "tempo": "2-0-1", "rest_sec": 30, "target_rpe": 8,
         "notes": "Rotate throughout the press.\nFinish with biceps beside your ears."},
        {"pod": 5, "exercise_id": "ex_lat_front_raise", "exercise_name": "Lateral Raise + Front Raise (Superset)",
         "sets": 3, "reps": "8", "tempo": "2-0-1", "rest_sec": 30, "target_rpe": 8,
         "machines": ["Lateral Raise", "Front Raise"],
         "notes": "8 lateral raises + 8 front raises per set.\nLift to shoulder height.\nControl every rep."},
        {"pod": 6, "exercise_id": "ex_bb_curl", "exercise_name": "Barbell Bicep Curl",
         "sets": 3, "reps": "8", "tempo": "2-0-2", "rest_sec": 30, "target_rpe": 8,
         "notes": "Keep elbows tucked by your sides.\nControl the lowering phase."},
        {"pod": 7, "exercise_id": "ex_core_upper", "exercise_name": "Core Finisher",
         "sets": 3, "reps": "30s", "tempo": "—", "rest_sec": 30, "target_rpe": 7,
         "machines": ["Plate Pass Crunches", "Plate Twists"],
         "notes": "30 sec plate pass crunches / 30 sec plate twists.\nBrace your core.\nRotate through the torso."},
    ],
}
