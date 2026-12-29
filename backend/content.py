from datetime import timedelta

"""Static program & nutrition content for HyperFit Mitcham."""

# ---- HYROX simulation: 7 workout stations, 8 runs ------------------------
# Week 1 = 3:00 at every station, +10s each week, Week 12 = 4:50.
HYROX_STATIONS = [
    {"n": 1, "name": "Run 1", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 2, "name": "Ski Erg", "type": "distance", "unit": "m", "track": "Distance in metres", "weight": None, "cue": "Maintain a strong rhythm and drive down through your core."},
    {"n": 3, "name": "Run 2", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 4, "name": "Row Erg", "type": "distance", "unit": "m", "track": "Distance in metres", "weight": None, "cue": "Push through your legs first, then pull the handle towards your chest."},
    {"n": 5, "name": "Run 3", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 6, "name": "Sled Push & Pull", "type": "distance", "unit": "m", "track": "Total distance in metres", "weight": "Men 150kg · Women 100kg", "cue": "Stay low, take short steps and maintain constant pressure on the sled."},
    {"n": 7, "name": "Run 4", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 8, "name": "Sandbag Lunges", "type": "distance", "unit": "m", "track": "Distance in metres", "weight": "20kg", "cue": "Keep your chest upright and drive through your front heel."},
    {"n": 9, "name": "Run 5", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 10, "name": "Burpee Broad Jumps", "type": "reps", "unit": "reps", "track": "Total repetitions", "weight": None, "cue": "Land softly, stay low and move directly into the next burpee."},
    {"n": 11, "name": "Run 6", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 12, "name": "Farmers Carry", "type": "distance", "unit": "m", "track": "Distance in metres", "weight": "Men 24kg · Women 16kg each hand", "cue": "Keep your chest tall, brace your core and take quick, controlled steps."},
    {"n": 13, "name": "Run 7", "type": "run", "unit": "m", "track": "Distance on watch", "weight": None},
    {"n": 14, "name": "Wall Balls", "type": "reps", "unit": "reps", "track": "Total repetitions", "weight": "Men 6kg · Women 4kg", "cue": "Use your legs to drive the ball upward and catch it as you lower into the next squat."},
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
        {"label": "Boxing · The Hyper Chamber", "value": "5:00am – 10:00pm"},
        {"label": "Recovery Hub", "value": "5:00am – 10:00pm"},
    ],
}

# The Home page opener: who HYPERFIT360 is, then the programs we run. Written
# rather than listed, and served from here so the copy can be reworded without
# an app store release. Hybrid and Boxing are classes, not programs, so they're
# described under `facilities` instead of sitting in the program list.
HOME_WELCOME = {
    "heading": "Welcome to HYPERFIT360",
    "tagline": "Your training. Your progress. Your community.",
    # Paragraphs, split on the blank line by whatever renders this.
    "intro": "Your connection to everything Hyperfit Mitcham — inside and outside the gym.\n\n"
             "Track your workouts and follow your progress across Hybrid, strength, HYROX and boxing. "
             "Connect with our nutrition partners, make recovery part of your routine and stay up to "
             "date with community news, events and challenges.\n\n"
             "Whether you're getting started or chasing your next personal best, you've got coaches who "
             "know your name and a community backing you.",
    "sign_off": "Train with purpose. Build consistency. See your progress.",
    "programs_lead": "The programs we run",
    "programs": [
        {"key": "strength", "title": "Strength", "icon": "barbell", "accent": "#60A5FA",
         "desc": "Upper and lower body blocks on {strength_block} progression, logged set by set. Seven pods a "
                 "session on a timed rotation, so the weight goes up as you do and the app remembers "
                 "exactly where you got to. Best if you want to get measurably stronger and see it in "
                 "the numbers."},
        {"key": "hyrox", "title": "HYROX", "icon": "stopwatch", "accent": "#A3E635",
         "desc": "The full race simulation at competition weights — seven stations and eight runs: "
                 "ski, row, sled, sandbag lunges, burpee broad jumps, farmers carry and wall balls, "
                 "with a run between every one. "
                 "A 12-week progression with a target time on every week. Best if you're racing, or you "
                 "want the engine of someone who does."},
        {"key": "twelve", "title": "Youth Program", "icon": "ribbon", "accent": "#A78BFA",
         "tagline": "Build strength. Grow confidence. See your progress.",
         "desc": "A fully coached, 12-week journey with five training sessions and one recovery session "
                 "each week. Develop your strength, running and endurance through a plan tailored to your "
                 "goals, with regular coach check-ins to keep you supported and accountable.\n\n"
                 "Explore mentoring opportunities in football, HYROX, netball and running, helping you "
                 "build confidence and learn from experience in your chosen sport.\n\n"
                 "Compare your Week 1 and Week 12 results with a progress report showing how far you've "
                 "come and what to work towards next.\n\n"
                 "For young athletes ready to build better habits and take their training seriously."},
        {"key": "pt", "title": "Personal Training", "icon": "person", "accent": "#34D399",
         "desc": "One-on-one coaching with a program built around you and nobody else — strength, fat "
                 "loss, rehab or sport-specific performance. Your coach adjusts the plan as you progress "
                 "and keeps you accountable between sessions. Best if you're working around an injury, a "
                 "deadline, or a goal that's yours alone."},
    ],
    "facilities_lead": "Also included",
    "facilities": "Your membership also covers 24/7 open gym access on the ground floor, coach-led and "
                  "automated boxing classes in The Hyper Chamber, and the Recovery Hub — hot and cold "
                  "baths plus an infrared sauna in a private room for up to four people.",
}



# ---- Which strength block is on the wall --------------------------------
# Members see one Upper/Lower sheet at a time. To put the next program up, add
# it to CLUB_ROTATION with its Monday - nothing else moves, and the sheets
# below stay where they are for when a block comes back round.
def club_week_sessions(today=None) -> set:
    """Sessions that run to the club's calendar rather than a member's tally.

    The strength block on the wall and the Hybrid classes are all in the same
    week together. HYROX is not here: it is a twelve-week simulation a member
    starts when they start it, not something the club puts up on a Monday.
    """
    return set(STRENGTH_BLOCKS[active_strength_block(today)]) | set(active_hybrid_sessions(today))


def active_strength_week(today=None) -> int:
    """Which week of the block the club is in, counting from the Monday it went up.

    Clamped to the block's length: a block left up past its last week keeps
    reading as the last week rather than running away into week 14.
    """
    import clock
    from datetime import date

    today = today or clock.today()
    try:
        started = date.fromisoformat(active_strength_started(today))
    except ValueError:
        return 1
    # From the Monday of each week, so a block started on a Monday and read on
    # the Sunday after is still week 1.
    start_monday = started - timedelta(days=started.weekday())
    this_monday = today - timedelta(days=today.weekday())
    week = ((this_monday - start_monday).days // 7) + 1
    return max(1, min(active_strength_weeks(today=today), week))


def welcome_copy() -> dict:
    """HOME_WELCOME with the block's own length written into the copy.

    The Strength blurb says how long the block runs, and that changes whenever
    the club puts a new program on the wall. Filling it in here means the words
    cannot drift from the sheet a member is actually training.
    """
    weeks = active_strength_weeks()
    # "an 8-week", but "a 5-week": the article follows how the number is said.
    article = "an" if str(weeks).startswith(("8", "11", "18")) else "a"
    block = f"{article} {weeks}-week"
    programs = [{**p, "desc": p["desc"].replace("{strength_block}", block)}
                for p in HOME_WELCOME["programs"]]
    return {**HOME_WELCOME, "programs": programs}


def active_strength_weeks(default: int = 8, today=None) -> int:
    """How many weeks the block currently on the wall runs for.

    Each block is its own length - #1 five weeks, #2 six, #3 and #4 eight, #5 six - and
    the progress bar has to follow whichever one is up rather than a number
    typed in somewhere else.
    """
    active = STRENGTH_BLOCKS[active_strength_block(today)]
    for session in _ALL_STRENGTH_SESSIONS:
        if session["id"] in active:
            return (session.get("block") or {}).get("weeks") or default
    return default


STRENGTH_BLOCKS = {
    "p1": ["sess_upper_p1", "sess_lower_p1"],
    "p2": ["sess_upper_p2", "sess_lower_p2"],
    "p3": ["sess_upper", "sess_lower"],
    "p4": ["sess_upper_p4", "sess_lower_p4"],
    "p5": ["sess_upper_p5", "sess_lower_p5"],
}
HYBRID_BLOCKS = {
    # Hybrid X stays defined but off the card - see the comment on _CLASS_TYPES.
    "h1": ["sess_hybrid_core", "sess_hybrid_power"],
    "h2": ["sess_hybrid_conditioning", "sess_hybrid_power_p2"],
}

# What is on the wall, by the Monday it went up. The club changes Strength and
# Hybrid together, and the app follows this list on its own: add the next block
# with its start date ahead of time and members see it that Monday, with no
# deploy on the day. Week 1 is the week containing `from`.
CLUB_ROTATION = [
    {"from": "2026-09-14", "strength": "p3", "hybrid": "h1"},
    # Started in the gym the week of 2 November, a week before #3's eighth.
    {"from": "2026-11-02", "strength": "p4", "hybrid": "h2"},
    # Program #5, six weeks, straight after #4's eighth week. Hybrid stays on 02.
    {"from": "2026-12-28", "strength": "p5", "hybrid": "h2"},
]


def _rotation(today=None) -> dict:
    """The rotation entry in force on `today` (club time)."""
    import clock
    from datetime import date
    today = today or clock.today()
    current = CLUB_ROTATION[0]
    for entry in CLUB_ROTATION:
        if date.fromisoformat(entry["from"]) <= today:
            current = entry
    return current


def active_strength_block(today=None) -> str:
    return _rotation(today)["strength"]


def active_strength_started(today=None) -> str:
    return _rotation(today)["from"]


def active_hybrid_sessions(today=None) -> list:
    return list(HYBRID_BLOCKS[_rotation(today)["hybrid"]])


def strength_schedule(today=None) -> list:
    """The strength program's week as it stands: Lower on Tuesday, Upper on Thursday.

    The program document in the database was written with Program #3's sheets,
    and the Strength Lab, Train and Home screens read their week from it - so
    after the switch they kept showing #3 while the Programs tab showed #4.
    """
    ids = STRENGTH_BLOCKS[active_strength_block(today)]
    return [{"day": "tuesday", "session_id": next(i for i in ids if "lower" in i)},
            {"day": "thursday", "session_id": next(i for i in ids if "upper" in i)}]


def strength_program_name(today=None) -> str:
    """What the screens call the program on the wall, e.g. "Strength Lab · Program #4"."""
    ids = STRENGTH_BLOCKS[active_strength_block(today)]
    label = next((s["block"]["label"] for s in _ALL_STRENGTH_SESSIONS if s["id"] in ids), None)
    return f"Strength Lab · {label}" if label else "Strength Lab"


def __getattr__(name):
    """`content.ACTIVE_STRENGTH_BLOCK` and friends, worked out on the day.

    They used to be constants, read once when the server started, so moving to
    the next block meant a deploy that Monday. Callers that need today's answer
    inside a long-running server use the functions above.
    """
    if name == "ACTIVE_STRENGTH_BLOCK":
        return active_strength_block()
    if name == "ACTIVE_STRENGTH_STARTED":
        return active_strength_started()
    if name == "CLASS_TYPES":
        return class_types()
    raise AttributeError(f"module 'content' has no attribute {name!r}")


# ---- Class types (pod/station tracked classes) --------------------------
# Each class is tracked like Strength: pods with 3 working sets x 10 reps by default.
# A pod can have 2 machines -> the member logs a separate set-group per machine.
# The cards. Strength and Hybrid have no fixed session list here: class_types()
# fills in whatever CLUB_ROTATION has on the wall that day.
_CLASS_TYPES = [
    {"key": "strength", "title": "Strength", "tag": "Upper & Lower", "logo": "strength", "accent": "#60A5FA",
     "icon": "barbell-outline", "blurb": "Upper & lower strength progression.",
     "sessions": None},
    {"key": "hyrox", "title": "HYROX", "tag": "12-Week Simulation", "logo": "hyrox", "accent": "#A3E635",
     "icon": "stopwatch-outline", "blurb": "7 stations, 8 runs. The full race simulation.",
     "route": "/hyrox", "sessions": []},
    # Hybrid X is not listed: its circuit changes week to week, so a fixed
    # sheet on a member's phone was wrong more often than it was right. The
    # session stays defined for whenever the club wants it back.
    {"key": "hybrid", "title": "Hybrid", "tag": None, "logo": "hybrid", "accent": "#22E4E4",
     "icon": "flash-outline", "blurb": "41-minute AMRAP classes.", "about": None,
     "sessions": None},
    {"key": "boxing", "title": "Boxing", "tag": "The Hyper Chamber", "logo": "boxing", "accent": "#F472B6",
     "icon": "hand-left-outline", "blurb": "Coach-led and automated rounds in The Hyper Chamber.",
     "about": "Boxing in The Hyper Chamber, coach-led or automated on the screens. There is no sheet "
              "to fill in - log how the class felt, how hard you worked and anything you want your "
              "coach to know.",
     "route": "/(member)/boxing", "sessions": []},
]

# The Hybrid card names the classes, so its wording moves with the block.
HYBRID_CARD = {
    "h1": {"tag": "Core · Power",
           "about": "Hybrid Core and Hybrid Power are 41-minute AMRAP classes: four pods of 8 minutes, "
                    "with active recovery on the treadmill, ski, row and bike."},
    "h2": {"tag": "Conditioning · Power",
           "about": "Hybrid Conditioning and Hybrid Power are 41-minute AMRAP classes: four pods of "
                    "8 minutes worked in pairs, with active recovery on the treadmill, ski, row and bike."},
}


def class_types(today=None) -> list:
    """The class cards as they stand on `today`, with the blocks on the wall."""
    rotation = _rotation(today)
    out = []
    for c in _CLASS_TYPES:
        c = dict(c)
        if c["key"] == "strength":
            c["sessions"] = list(STRENGTH_BLOCKS[rotation["strength"]])
        elif c["key"] == "hybrid":
            c["sessions"] = list(HYBRID_BLOCKS[rotation["hybrid"]])
            c.update(HYBRID_CARD[rotation["hybrid"]])
        out.append(c)
    return out


# session_id -> (title, focus, category, pods[]) for simple class sessions.
# Empty now: Hybrid moved to full session definitions (HYBRID_SESSIONS).
CLASS_SESSION_DEFS = {}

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

# ---- Strength Lab · Program #3 ----------------------------------------------
# Session sheet: 3-min warm-up, 3-min demo, 6 min per pod, 6 working pods, then a
# 2-minute core finisher. The sheet gives no rep target or tempo, so pods carry
# 3 working sets (the club's standard) and members enter the reps they do.
# Each pod `track`s one of: "sets" (load x reps), "rounds" (AMRAP) or "done".
_STRENGTH_TIMING = ["3-min warm-up", "3-min demonstration", "6 min per pod",
                    "6 working pods", "Core finisher · 2 min"]
_STRENGTH_FOCUS = ["Controlled reps", "Quality form", "Progressive load"]

LOWER_BODY_SESSION = {
    "id": "sess_lower", "program_id": "prog_8wk", "day": "tuesday", "title": "Lower Body",
    "focus": "Program #3 · Lower-Body Strength",
    "block": {"label": "Program #3", "weeks": 8, "station_minutes": 6, "sets": 3},
    "timing": _STRENGTH_TIMING, "focus_points": _STRENGTH_FOCUS,
    "instructions": ["Track your sets at each pod."],
    "pods": [
        {"pod": 1, "exercise_id": "ex_p3_front_squat", "exercise_name": "Barbell Front Squat (or Back Squat)",
         "track": "sets", "sets": 3,
         "notes": "Keep your chest tall and elbows high.\nBrace your core and drive through the middle of your foot."},
        {"pod": 2, "exercise_id": "ex_p3_hip_thrust", "exercise_name": "Barbell Hip Thrust",
         "track": "sets", "sets": 3,
         "notes": "Drive through your heels and squeeze your glutes at the top.\nKeep your chin tucked and don't overextend your back."},
        {"pod": 3, "exercise_id": "ex_p3_bstance_rdl", "exercise_name": "B-Stance RDL (Smith Machine)",
         "track": "sets", "sets": 3,
         "notes": "Keep a soft bend in your front knee and hinge at the hips.\nFeel the stretch through your hamstring."},
        {"pod": 4, "exercise_id": "ex_p3_calf_legext", "exercise_name": "Leg Press Calf Raise + Leg Extension (Superset)",
         "track": "sets", "sets": 3, "machines": ["Leg Press Calf Raise", "Leg Extension"],
         "notes": "Full range of motion on the leg press.\nExtend through your quads without locking your knees hard."},
        {"pod": 5, "exercise_id": "ex_p3_db_split_squat", "exercise_name": "Dumbbell Split Squat",
         "track": "sets", "sets": 3,
         "notes": "Keep your torso upright and front knee tracking over your foot.\nLower straight down under control."},
        {"pod": 6, "exercise_id": "ex_p3_lying_ham_curl", "exercise_name": "Lying Hamstring Curl",
         "track": "sets", "sets": 3,
         "notes": "Control the movement in both directions and squeeze at the top.\nAvoid using momentum."},
        {"pod": 7, "exercise_id": "ex_p3_core_lower", "exercise_name": "Core Finisher", "label": "Finisher",
         "track": "done", "finisher": True,
         "items": [{"name": "Front Plank", "detail": "1 min"},
                   {"name": "Side Plank", "detail": "30 sec each side"}]},
    ],
}

UPPER_BODY_SESSION = {
    "id": "sess_upper", "program_id": "prog_8wk", "day": "thursday", "title": "Upper Body",
    "focus": "Program #3 · Upper-Body Strength",
    "block": {"label": "Program #3", "weeks": 8, "station_minutes": 6, "sets": 3},
    "timing": _STRENGTH_TIMING, "focus_points": _STRENGTH_FOCUS,
    "instructions": ["Track your sets at each pod."],
    "pods": [
        {"pod": 1, "exercise_id": "ex_p3_ohp", "exercise_name": "Standing Overhead Barbell Press",
         "track": "sets", "sets": 3,
         "notes": "Brace your core and keep your ribs down.\nPress overhead without leaning back."},
        {"pod": 2, "exercise_id": "ex_p3_band_dips", "exercise_name": "Band-Assisted Dips",
         "track": "sets", "sets": 3,
         "notes": "Keep your shoulders down and lower under control.\nUse the band for assistance."},
        {"pod": 3, "exercise_id": "ex_p3_landmine_press", "exercise_name": "Kneeling Single-Arm Landmine Press",
         "track": "sets", "sets": 3,
         "notes": "Brace your core and squeeze the kneeling-side glute.\nPress without rotating."},
        {"pod": 4, "exercise_id": "ex_p3_rearfly_tricep", "exercise_name": "Reverse Flyes + Triceps Press (Machine)",
         "track": "sets", "sets": 3, "machines": ["Reverse Flyes", "Triceps Press"],
         "notes": "Control the flyes and squeeze your shoulder blades.\nPin your elbows on the presses."},
        {"pod": 5, "exercise_id": "ex_p3_db_row", "exercise_name": "Single-Arm Dumbbell Bent-Over Row",
         "track": "sets", "sets": 3,
         "notes": "Keep your hips square and spine neutral.\nDrive your elbow towards your hip."},
        {"pod": 6, "exercise_id": "ex_p3_ez_curl_21s", "exercise_name": "EZ-Bar Biceps Curls — 21s",
         "track": "sets", "sets": 3, "reps": "21",
         "notes": "Keep your elbows fixed with no swinging.\n7 lower, 7 upper and 7 full reps."},
        {"pod": 7, "exercise_id": "ex_p3_core_upper", "exercise_name": "Core Finisher", "label": "Finisher",
         "track": "done", "finisher": True,
         "items": [{"name": "Side Taps", "detail": "1 min"},
                   {"name": "Crunches", "detail": "1 min"}]},
    ],
}


# ---- Hybrid -----------------------------------------------------------------
# Core and Power are 41-minute AMRAP classes (4 pods x 8 min, 6 people per pod);
# members log rounds per pod on their phone while the leaderboard stays on the
# gym whiteboard. Hybrid X, the timed 10-station circuit, is kept below but is
# not on the card - see the comment on _CLASS_TYPES.
_AMRAP_TIMING = ["3-min warm-up", "3-min demonstration", "8 min per pod", "1-min changeover"]
_AMRAP_INSTRUCTIONS = [
    "Complete as many rounds as possible.",
    "Track the total rounds completed in each circuit for the leaderboard.",
    "Update the whiteboard after each pod.",
]

HYBRID_CORE_SESSION = {
    "id": "sess_hybrid_core", "program_id": "prog_hybrid", "category": "hybrid", "day": "flex",
    "title": "Hybrid Core", "focus": "Core Conditioning AMRAP", "format": "amrap",
    "timing": _AMRAP_TIMING, "total_minutes": 41, "setup": "4 working pods · 6 people per pod",
    "instructions": _AMRAP_INSTRUCTIONS,
    "pods": [
        {"pod": 1, "exercise_id": "ex_hcore_p1", "exercise_name": "Bicycle Abs + Russian Twists",
         "track": "rounds", "active_recovery": "Treadmill",
         "items": [
             {"name": "Bicycle Abs", "detail": "× 20",
              "cue": "Keep your lower back pressed down and rotate your shoulder towards the opposite knee."},
             {"name": "Seated Med-Ball Russian Twists", "detail": "× 20",
              "cue": "Keep your chest tall and rotate the ball from hip to hip under control."}]},
        {"pod": 2, "exercise_id": "ex_hcore_p2", "exercise_name": "TRX Single-Leg Squat + Squat Pulses",
         "track": "rounds", "active_recovery": "Ski Erg", "equipment": "TRX Straps",
         "items": [
             {"name": "Single-Leg Squat", "detail": "× 10 each side",
              "cue": "Keep your chest tall, use the straps for balance and drive through your heel."},
             {"name": "Squat Pulses (Straps)", "detail": "× 20",
              "cue": "Stay low, keep your knees tracking over your toes and maintain tension throughout."}]},
        {"pod": 3, "exercise_id": "ex_hcore_p3", "exercise_name": "Tricep Extensions + Front & Lateral Raises",
         "track": "rounds", "active_recovery": "Row Erg",
         "items": [
             {"name": "Tricep Extensions", "detail": "× 20",
              "cue": "Keep your elbows tucked in and pointed forward; extend fully without locking out hard."},
             {"name": "Front & Lateral Raises", "detail": "× 10",
              "cue": "Raise with control to shoulder height and avoid using momentum or shrugging your traps."}]},
        {"pod": 4, "exercise_id": "ex_hcore_p4", "exercise_name": "Crunches + Windscreen Wipers",
         "track": "rounds", "active_recovery": "Assault Bike",
         "items": [
             {"name": "Crunches", "detail": "× 20",
              "cue": "Lift through your core and keep your neck relaxed throughout each repetition."},
             {"name": "Windscreen Wipers", "detail": "× 10 each side",
              "cue": "Keep your shoulders pinned down and move your legs side to side under control."}]},
    ],
}

HYBRID_POWER_SESSION = {
    "id": "sess_hybrid_power", "program_id": "prog_hybrid", "category": "hybrid", "day": "flex",
    "title": "Hybrid Power", "focus": "Hybrid AMRAP", "format": "amrap",
    "timing": _AMRAP_TIMING, "total_minutes": 41, "setup": "4 working pods · 6 people per pod",
    "instructions": _AMRAP_INSTRUCTIONS,
    "pods": [
        {"pod": 1, "exercise_id": "ex_hpow_p1", "exercise_name": "Goblet Squats + Kettlebell Swings",
         "track": "rounds", "active_recovery": "Treadmill",
         "items": [
             {"name": "Kettlebell Goblet Squats", "detail": "× 10",
              "cue": "Keep your chest tall and drive through your heels."},
             {"name": "Kettlebell Swings", "detail": "× 10",
              "cue": "Hinge through your hips and squeeze your glutes at the top."}]},
        {"pod": 2, "exercise_id": "ex_hpow_p2", "exercise_name": "Band Jumps + Band Rows",
         "track": "rounds", "active_recovery": "Ski Erg",
         "items": [
             {"name": "Explosive Band Jumps", "detail": "× 10", "setup": "Band secured to bar",
              "cue": "Land softly with bent knees and reset before each jump."},
             {"name": "Resistance-Band Rows", "detail": "× 10",
              "cue": "Pull your elbows back and squeeze your shoulder blades together."}]},
        {"pod": 3, "exercise_id": "ex_hpow_p3", "exercise_name": "Thrusters + Romanian Deadlifts",
         "track": "rounds", "active_recovery": "Row Erg",
         "items": [
             {"name": "Barbell Thrusters", "detail": "× 10",
              "cue": "Drive through your legs and finish with the bar overhead."},
             {"name": "Barbell Romanian Deadlifts", "detail": "× 10",
              "cue": "Keep the bar close and push your hips backwards."}]},
        {"pod": 4, "exercise_id": "ex_hpow_p4", "exercise_name": "Reverse Lunges + Ground-to-Overhead",
         "track": "rounds", "active_recovery": "Bike",
         "items": [
             {"name": "Plate Reverse Lunges", "detail": "× 10",
              "cue": "Step back under control and drive through your front heel."},
             {"name": "Plate Ground-to-Overhead", "detail": "× 10",
              "cue": "Keep the plate close and use your legs to drive it overhead."}]},
    ],
}


# ---- Classes logged as a check-in, not set by set -------------------------
# Hybrid X and Boxing are coach-led: nobody is standing at a station writing
# down kilos. What the coach actually wants back is how it felt, how hard it
# was, and anything the member wants to say.
FEEL_OPTIONS = ["Great", "Good", "OK", "Flat", "Sore"]
FEEL_PROMPT = "How did it feel?"
EFFORT_PROMPT = "Effort (1-10)"


def _station(n, exercise_id, name, cues):
    return {"pod": n, "exercise_id": exercise_id, "exercise_name": name, "label": f"Station {n}",
            "track": "done", "notes": "\n".join(cues)}


HYBRID_X_SESSION = {
    "id": "sess_hybrid_x", "program_id": "prog_hybrid", "category": "hybrid", "day": "flex",
    "title": "Hybrid X", "focus": "10-Station Circuit", "format": "stations",
    # Logged as a check-in: the stations below are the run sheet, not a log book.
    "log_style": "feel",
    "round_timing": [
        {"label": "Rounds 1 & 2", "work_sec": 60, "changeover_sec": 30},
        {"label": "Round 3", "work_sec": 30, "changeover_sec": 20},
    ],
    "rest_between_rounds_sec": 90,
    "instructions": ["Work through the stations in order."],
    "pods": [
        _station(1, "ex_hx_treadmill", "Treadmill",
                 ["Maintain a controlled, sustainable pace.", "Stay tall and land softly."]),
        _station(2, "ex_hx_sled", "Sled Push & Pull",
                 ["Stay low and drive strongly through your legs.", "Keep your core braced throughout."]),
        _station(3, "ex_hx_ski", "Ski Erg",
                 ["Drive down using your core and hips.", "Keep your arms long and control the return."]),
        _station(4, "ex_hx_db_thruster", "Dumbbell Thrusters",
                 ["Keep your chest tall and knees tracking over your toes.", "Drive through your legs and press overhead."]),
        _station(5, "ex_hx_bike", "Bike",
                 ["Maintain a consistent cadence.", "Keep your upper body relaxed and breathe steadily."]),
        _station(6, "ex_hx_mb_toss", "Med Ball Over-Shoulder Toss",
                 ["Squat down with your chest tall and back neutral.",
                  "Drive through your legs and hips, tossing the ball over your shoulder."]),
        _station(7, "ex_hx_assault", "Assault Bike",
                 ["Push and pull strongly with your arms.", "Drive through your legs and maintain a steady rhythm."]),
        _station(8, "ex_hx_farmers", "Farmers Carry",
                 ["Stand tall with your shoulders back.", "Take controlled steps and keep your core braced."]),
        _station(9, "ex_hx_row", "Row Erg",
                 ["Drive with your legs before pulling with your arms.", "Control the recovery: arms, body, then legs."]),
        _station(10, "ex_hx_db_chest", "Dumbbell Chest Press",
                 ["Keep your shoulders back and feet firmly planted.", "Lower the dumbbells with control and press upwards."]),
    ],
}


# ---------------------------------------------------------------------------
# Strength Lab Program #1: the Upper and Lower boards. Members choose between
# this and Program #3, so both sets of sheets live here side by side.
# ---------------------------------------------------------------------------
_P1_TIMING = ["5 strength stations", "6 min per station", "30 sec changeover",
              "Core station · 6 min", "4 working sets per station"]
_P1_FOCUS = ["Controlled tempo", "Full range of motion", "Add load as form holds"]
_P1_CORE_PROTOCOL = "30 sec ON / 30 sec OFF × 3 rounds each exercise"

LOWER_P1_SESSION = {
    "id": "sess_lower_p1", "program_id": "prog_8wk", "day": "tuesday", "title": "Lower Body",
    "focus": "Program #1 · Lower-Body Strength",
    "block": {"label": "Program #1", "weeks": 5, "station_minutes": 6, "sets": 4},
    "timing": _P1_TIMING, "focus_points": _P1_FOCUS,
    "instructions": ["Track your sets at each station.",
                     "Four working sets per station, 30 seconds to change over."],
    "pods": [
        {"pod": 1, "exercise_id": "ex_p1_back_squat", "exercise_name": "Back Squat",
         "track": "sets", "sets": 4, "reps": "6-8",
         "notes": "Tempo: 3 sec down, 1 sec pause, drive up.\nBrace before you unrack and keep your chest tall."},
        {"pod": 2, "exercise_id": "ex_p1_deadlift", "exercise_name": "Conventional Deadlift",
         "track": "sets", "sets": 4, "reps": "5-6",
         "notes": "Reset every rep.\nControlled movement - no bouncing off the floor."},
        {"pod": 3, "exercise_id": "ex_p1_legpress_curl", "exercise_name": "Leg Press & Leg Curls Machine",
         "track": "sets", "sets": 4, "reps": "8-10", "machines": ["Leg Press", "Leg Curl"],
         "notes": "2 sec lowering phase on both machines.\nFull range, no locking the knees hard at the top."},
        {"pod": 4, "exercise_id": "ex_p1_db_rdl", "exercise_name": "Dumbbell RDLs",
         "track": "sets", "sets": 4, "reps": "8-10",
         "notes": "Hinge the hips, controlled movement.\nAngle your feet in to work the outside hamstring."},
        {"pod": 5, "exercise_id": "ex_p1_calf_raise", "exercise_name": "Standing Calf Raises",
         "track": "sets", "sets": 4, "reps": "8-10",
         "notes": "2 sec pause at the top.\nLower all the way for the stretch."},
        {"pod": 6, "exercise_id": "ex_p1_core_lower", "exercise_name": "Core", "label": "Core station",
         "track": "done", "finisher": True, "protocol": _P1_CORE_PROTOCOL,
         "items": [{"name": "Dead Bug", "detail": "30 sec on / 30 sec off × 3"},
                   {"name": "Plank Shoulder Taps", "detail": "30 sec on / 30 sec off × 3"}]},
    ],
}

UPPER_P1_SESSION = {
    "id": "sess_upper_p1", "program_id": "prog_8wk", "day": "thursday", "title": "Upper Body",
    "focus": "Program #1 · Upper-Body Strength",
    "block": {"label": "Program #1", "weeks": 5, "station_minutes": 6, "sets": 4},
    "timing": _P1_TIMING, "focus_points": _P1_FOCUS,
    "instructions": ["Track your sets at each station.",
                     "Four working sets per station, 30 seconds to change over."],
    "pods": [
        {"pod": 1, "exercise_id": "ex_p1_bench", "exercise_name": "Barbell Bench Press",
         "track": "sets", "sets": 4, "reps": "6-8",
         "notes": "Tempo: 3 sec down, 1 sec pause, press.\nKeep your feet planted and shoulder blades back."},
        {"pod": 2, "exercise_id": "ex_p1_incline_db", "exercise_name": "Incline Dumbbell Press",
         "track": "sets", "sets": 4, "reps": "8-10",
         "notes": "Full range of motion.\nLower under control to the stretch, then press."},
        {"pod": 3, "exercise_id": "ex_p1_cs_row", "exercise_name": "Chest-Supported Dumbbell Row",
         "track": "sets", "sets": 4, "reps": "8-10",
         "notes": "2 second squeeze at the top.\nPull with your back, not your arms."},
        {"pod": 4, "exercise_id": "ex_p1_db_shoulder_press", "exercise_name": "Standing Dumbbell Shoulder Press",
         "track": "sets", "sets": 4, "reps": "8-10",
         "notes": "Strict press, no leg drive.\nRibs down, press straight overhead."},
        {"pod": 5, "exercise_id": "ex_p1_arms_superset", "exercise_name": "Bicep Curl + Tricep Extension (Superset)",
         "track": "sets", "sets": 4, "reps": "10-12",
         "machines": ["Standing Dumbbell Bicep Curl", "Dumbbell Tricep Overhead Extension"],
         "notes": "10-12 reps on each, back to back.\nElbows still on both movements."},
        {"pod": 6, "exercise_id": "ex_p1_core_upper", "exercise_name": "Core", "label": "Core station",
         "track": "done", "finisher": True, "protocol": _P1_CORE_PROTOCOL,
         "items": [{"name": "Weighted Sit-Ups", "detail": "30 sec on / 30 sec off × 3"},
                   {"name": "Plate Hold", "detail": "30 sec on / 30 sec off × 3"}]},
    ],
}

STRENGTH_P1_SESSIONS = (LOWER_P1_SESSION, UPPER_P1_SESSION)


# ---------------------------------------------------------------------------
# Strength Lab Program #2: the six-week block. Six strength pods at five
# minutes, then the core pod - the boards number the core as pod 7, so the app
# does too.
# ---------------------------------------------------------------------------
_P2_TIMING = ["6 strength pods", "5 min per pod", "30 sec changeover",
              "Core pod · 5 min", "4 working sets per pod", "8 reps per set"]
_P2_FOCUS = ["8 reps every set", "Control the lowering phase", "Add load as form holds"]
_P2_CORE_PROTOCOL = "30 sec ON / 30 sec OFF × 3 rounds each exercise"
_P2_BLOCK = {"label": "Program #2", "weeks": 6, "station_minutes": 5, "sets": 4}
_P2_INSTRUCTIONS = ["Track your sets at each pod.",
                    "Four working sets of eight, 30 seconds to change over."]

LOWER_P2_SESSION = {
    "id": "sess_lower_p2", "program_id": "prog_8wk", "day": "tuesday", "title": "Lower Body",
    "focus": "Program #2 · Lower-Body Strength",
    "block": _P2_BLOCK, "timing": _P2_TIMING, "focus_points": _P2_FOCUS,
    "instructions": _P2_INSTRUCTIONS,
    "pods": [
        {"pod": 1, "exercise_id": "ex_p2_trap_bar_dl", "exercise_name": "Trap Bar Deadlifts",
         "track": "sets", "sets": 4, "reps": "8",
         "notes": "Run tall with a slight forward lean.\nLand softly under your hips and maintain a steady pace."},
        {"pod": 2, "exercise_id": "ex_p2_hip_thrust", "exercise_name": "Barbell Hip Thrust",
         "track": "sets", "sets": 4, "reps": "8",
         "notes": "Drive through your heels.\nSqueeze your glutes for 2 seconds at the top."},
        {"pod": 3, "exercise_id": "ex_p2_bulgarian", "exercise_name": "Bulgarian Split Squats",
         "track": "sets", "sets": 4, "reps": "8 each leg",
         "notes": "Stay tall through your torso.\nControl the lowering phase."},
        {"pod": 4, "exercise_id": "ex_p2_goblet_squat", "exercise_name": "Heel-Elevated Goblet Squats",
         "track": "sets", "sets": 4, "reps": "8",
         "notes": "Keep your chest tall and the kettlebell close to your body.\n"
                  "Drive your knees over your toes and push through your heels to stand."},
        {"pod": 5, "exercise_id": "ex_p2_legpress_curl", "exercise_name": "Leg Press & Hamstring Curl",
         "track": "sets", "sets": 4, "reps": "8", "machines": ["Leg Press", "Leg Extension"],
         "notes": "8 leg press, 8 leg extensions.\nDrive through your heels on the leg press.\n"
                  "Control every rep - avoid locking out."},
        {"pod": 6, "exercise_id": "ex_p2_calf_raise", "exercise_name": "Standing Calf Raises",
         "track": "sets", "sets": 4, "reps": "8",
         "notes": "Pause for 2 seconds at the top.\nLower slowly to a full stretch."},
        {"pod": 7, "exercise_id": "ex_p2_core_lower", "exercise_name": "Core", "label": "Core pod",
         "track": "done", "finisher": True, "protocol": _P2_CORE_PROTOCOL,
         "items": [{"name": "Bicycle Abs", "detail": "30 sec on / 30 sec off × 3"},
                   {"name": "Russian Twists", "detail": "30 sec on / 30 sec off × 3"}]},
    ],
}

UPPER_P2_SESSION = {
    "id": "sess_upper_p2", "program_id": "prog_8wk", "day": "thursday", "title": "Upper Body",
    "focus": "Program #2 · Upper-Body Strength",
    "block": _P2_BLOCK, "timing": _P2_TIMING, "focus_points": _P2_FOCUS,
    "instructions": _P2_INSTRUCTIONS,
    "pods": [
        {"pod": 1, "exercise_id": "ex_p2_bb_row", "exercise_name": "Bent Over Barbell Row",
         "track": "sets", "sets": 4, "reps": "8",
         "notes": "Pull elbows towards your hips.\nKeep your chest up and spine neutral."},
        {"pod": 2, "exercise_id": "ex_p2_incline_bench", "exercise_name": "Incline Barbell Bench Press",
         "track": "sets", "sets": 4, "reps": "8",
         "notes": "Control the bar to the upper chest.\nDrive through your feet and press straight up."},
        {"pod": 3, "exercise_id": "ex_p2_fly_pulldown", "exercise_name": "Chest Pec Fly + Lat Pulldown (Superset)",
         "track": "sets", "sets": 4, "reps": "8", "machines": ["Chest Pec Fly", "Lat Pulldown"],
         "notes": "8 pec fly reps, 8 lat pulldown reps.\nSqueeze the chest on every rep.\n"
                  "Pull elbows down with control."},
        {"pod": 4, "exercise_id": "ex_p2_arnold_press", "exercise_name": "Arnold Press",
         "track": "sets", "sets": 4, "reps": "8",
         "notes": "Rotate throughout the press.\nFinish with biceps beside your ears."},
        {"pod": 5, "exercise_id": "ex_p2_raises_superset", "exercise_name": "Lateral Raise + Front Raise (Superset)",
         "track": "sets", "sets": 4, "reps": "8", "machines": ["Lateral Raise", "Front Raise"],
         "notes": "8 lateral raises, 8 front raises.\nLift to shoulder height.\nControl every rep."},
        {"pod": 6, "exercise_id": "ex_p2_bb_curl", "exercise_name": "Barbell Bicep Curl",
         "track": "sets", "sets": 4, "reps": "8",
         "notes": "Keep elbows tucked by your sides.\nControl the lowering phase."},
        {"pod": 7, "exercise_id": "ex_p2_core_upper", "exercise_name": "Core Finisher", "label": "Core pod",
         "track": "done", "finisher": True, "protocol": _P2_CORE_PROTOCOL,
         "items": [{"name": "Plate Pass Crunches", "detail": "30 sec"},
                   {"name": "Plate Twists", "detail": "30 sec"}],
         "notes": "Brace your core.\nRotate through the torso."},
    ],
}

STRENGTH_P2_SESSIONS = (LOWER_P2_SESSION, UPPER_P2_SESSION)


# ---------------------------------------------------------------------------
# Strength Lab Program #4: the coach guides for 24 members across 6 pods.
# 4 per pod, 6 minutes per pod, 3 x 10; supersets are 10 of EACH exercise and
# unilateral moves 10 on EACH side. 47-minute class: warm-up, demo, a minute to
# find your pod and partner, six 6-minute rounds and a 4-minute core finish of
# eight 30-second intervals.
# ---------------------------------------------------------------------------
_P4_TIMING = ["3-min warm-up", "3-min demonstration", "1 min to find your pod + partner",
              "6 min per pod", "6 working pods", "Core finisher · 4 min"]
_P4_FOCUS = ["3 sets × 10 reps", "Supersets: 10 of each exercise",
             "Leave about two controlled reps in the tank"]
_P4_BLOCK = {"label": "Program #4", "weeks": 8, "station_minutes": 6, "sets": 3}
_P4_INSTRUCTIONS = ["Track your sets at each pod.",
                    "Partners alternate within the pod - rest is taken while your partner works.",
                    "Stop any movement that causes pain and ask your coach for an alternative."]
_P4_CORE_PROTOCOL = "8 × 30 sec, continuous"
_P4_CORE_ITEMS = [
    {"name": "Bicycle Abs", "detail": "30 sec", "cue": "Rotate through the trunk; avoid pulling the neck."},
    {"name": "V-Ups", "detail": "30 sec", "cue": "Control the lift and lowering; bent-knee tuck is the easier option."},
    {"name": "Side Taps", "detail": "30 sec", "cue": "Reach side to side with control; keep the neck relaxed."},
    {"name": "Crunches", "detail": "30 sec", "cue": "Lift the shoulder blades gently; exhale, avoid neck pulling."},
    {"name": "Side Plank - Left", "detail": "30 sec",
     "cue": "Support through the forearm; stack shoulder over elbow. Knees down to scale."},
    {"name": "Side Plank - Right", "detail": "30 sec", "cue": "Keep the hips lifted with steady breathing."},
    {"name": "Deadman's", "detail": "30 sec", "cue": "Your coach demonstrates the variation; brace and breathe."},
    {"name": "Plank Dips", "detail": "30 sec",
     "cue": "Small controlled hip movement; shoulders steady. Knees down to scale."},
]


def _p4_core(exercise_id: str) -> dict:
    return {"pod": 7, "exercise_id": exercise_id, "exercise_name": "Core Finisher", "label": "Finisher",
            "track": "done", "finisher": True, "protocol": _P4_CORE_PROTOCOL, "items": _P4_CORE_ITEMS}


LOWER_P4_SESSION = {
    "id": "sess_lower_p4", "program_id": "prog_8wk", "day": "tuesday", "title": "Lower Body",
    "focus": "Program #4 · Lower-Body Strength",
    "block": _P4_BLOCK, "timing": _P4_TIMING, "focus_points": _P4_FOCUS,
    "instructions": _P4_INSTRUCTIONS,
    "pods": [
        {"pod": 1, "exercise_id": "ex_p4_hip_thrust", "exercise_name": "Barbell Hip Thrust",
         "track": "sets", "sets": 3, "reps": "10",
         "notes": "Upper back supported; feet set for a strong, stable top position.\n"
                  "Keep ribs down and chin gently tucked; drive through your whole feet.\n"
                  "Pause and squeeze your glutes at the top without arching your lower back.\n"
                  "Scale: reduce the load, or do a floor glute bridge."},
        {"pod": 2, "exercise_id": "ex_p4_legpress_legext", "exercise_name": "Leg Press + Leg Extension (Superset)",
         "track": "sets", "sets": 3, "reps": "10 each", "machines": ["Leg Press", "Leg Extension"],
         "notes": "Leg press: back and pelvis stay on the pad; knees track in line with toes.\n"
                  "Use a controlled depth; no bouncing or forcefully locking your knees.\n"
                  "Extension: align your knee with the machine pivot and lower slowly.\n"
                  "Scale: reduce the load or range."},
        {"pod": 3, "exercise_id": "ex_p4_cable_kickback", "exercise_name": "Cable Glute Kickbacks (Ankle Straps)",
         "track": "sets", "sets": 3, "reps": "10 each leg",
         "notes": "Secure the ankle cuff; face the machine and hold the frame for balance.\n"
                  "Keep your pelvis square and standing knee soft; move the leg back from the hip.\n"
                  "Stop before your lower back arches; return slowly without swinging.\n"
                  "Scale: a light load and smaller range."},
        {"pod": 4, "exercise_id": "ex_p4_sumo_calf", "exercise_name": "DB Sumo Squat + Seated DB Calf Raise (Superset)",
         "track": "sets", "sets": 3, "reps": "10 each", "machines": ["DB Sumo Squat", "Seated DB Calf Raise"],
         "notes": "Squat: a comfortable wide stance; knees follow toes, heels stay down.\n"
                  "Keep the weight close and chest controlled; stand without snapping your knees.\n"
                  "Calves: sit with knees bent, weight padded above the knees; lift heels, pause, lower.\n"
                  "Scale: reduce the load or squat depth."},
        {"pod": 5, "exercise_id": "ex_p4_deadlift", "exercise_name": "Barbell Deadlift",
         "track": "sets", "sets": 3, "reps": "10",
         "notes": "Set the bar over midfoot; brace before lifting and keep it close.\n"
                  "Push through the floor; hips and shoulders rise together.\n"
                  "Stand tall without leaning back, lower under control and reset each rep.\n"
                  "Scale: reduce the load, or lift from stable rated blocks."},
        {"pod": 6, "exercise_id": "ex_p4_leg_raises", "exercise_name": "Side-Lying Outer-Leg + Inner-Leg Raises (Superset)",
         "track": "sets", "sets": 3, "reps": "10 each side, each move",
         "machines": ["Outer-Leg Raise", "Inner-Leg Raise"],
         "notes": "Outer leg: stack your hips, straighten the top leg and lift without rolling back.\n"
                  "Inner leg: bend the top leg across in front, foot supported; lift the straight bottom leg.\n"
                  "Keep lifts small and controlled; pause briefly, then lower slowly.\n"
                  "Scale: shorten the range or use the bent-knee version your coach shows."},
        _p4_core("ex_p4_core_lower"),
    ],
}

UPPER_P4_SESSION = {
    "id": "sess_upper_p4", "program_id": "prog_8wk", "day": "thursday", "title": "Upper Body",
    "focus": "Program #4 · Upper-Body Strength",
    "block": _P4_BLOCK, "timing": _P4_TIMING, "focus_points": _P4_FOCUS,
    "instructions": _P4_INSTRUCTIONS,
    "pods": [
        {"pod": 1, "exercise_id": "ex_p4_bench", "exercise_name": "Barbell Bench Press",
         "track": "sets", "sets": 3, "reps": "10",
         "notes": "Feet planted; shoulder blades set against the bench.\n"
                  "Lower with control, wrists over elbows; press smoothly.\n"
                  "Your partner spots: follow the bar and assist only when needed.\n"
                  "Scale: a lighter bar or dumbbells."},
        {"pod": 2, "exercise_id": "ex_p4_row_pulldown", "exercise_name": "Seated Row + Cable Straight-Arm Pulldown (Superset)",
         "track": "sets", "sets": 3, "reps": "10 each", "machines": ["Seated Row", "Straight-Arm Pulldown"],
         "notes": "Row: chest tall, shoulders relaxed; pull elbows back without rocking.\n"
                  "Pulldown: soft elbows, ribs down; sweep your arms towards your thighs.\n"
                  "Control both returns; don't turn the pulldown into a triceps press.\n"
                  "Scale: reduce load and range if your posture changes."},
        {"pod": 3, "exercise_id": "ex_p4_ohp", "exercise_name": "Standing Olympic Bar Shoulder Press",
         "track": "sets", "sets": 3, "reps": "10",
         "notes": "Brace your abdomen and glutes; keep ribs over pelvis.\n"
                  "Press overhead without leg drive or leaning backwards.\n"
                  "Bring the bar down under control; keep wrists stacked.\n"
                  "Scale: lighter dumbbells if the empty bar is too heavy."},
        {"pod": 4, "exercise_id": "ex_p4_reverse_fly", "exercise_name": "Dumbbell Reverse Fly",
         "track": "sets", "sets": 3, "reps": "10",
         "notes": "Hinge at the hips with a long, steady spine.\n"
                  "Soft elbows; raise your arms out to the sides without shrugging.\n"
                  "Control the lowering; avoid swinging the torso.\n"
                  "Scale: lighter dumbbells or a smaller range."},
        {"pod": 5, "exercise_id": "ex_p4_curl_triceps", "exercise_name": "Hammer Curl + Overhead DB Triceps Extension (Superset)",
         "track": "sets", "sets": 3, "reps": "10 each", "machines": ["Hammer Curl", "Overhead Triceps Extension"],
         "notes": "Curl: palms face in, elbows stay near your ribs; no body swing.\n"
                  "Extension: hold one dumbbell securely with both hands.\n"
                  "Keep ribs down, bend your elbows under control and extend smoothly.\n"
                  "Scale: reduce the load; use a comfortable elbow and shoulder range."},
        {"pod": 6, "exercise_id": "ex_p4_raises", "exercise_name": "DB Lateral Raise + DB Front Raise (Superset)",
         "track": "sets", "sets": 3, "reps": "10 each", "machines": ["Lateral Raise", "Front Raise"],
         "notes": "Keep a soft elbow bend and a steady torso.\n"
                  "Raise to roughly shoulder height without shrugging.\n"
                  "Lower slowly. Front raises use both arms together for ten reps.\n"
                  "Scale: lighter or no weights; don't swing to finish reps."},
        _p4_core("ex_p4_core_upper"),
    ],
}

STRENGTH_P4_SESSIONS = (LOWER_P4_SESSION, UPPER_P4_SESSION)


# ---------------------------------------------------------------------------
# Strength Lab Program #5: the six-week coaching guides (Lower Tuesday, Upper
# Thursday). Six pods and a 4-minute core finisher of eight 30-second moves.
# The guides defer to the class video for sets, reps and timings, so the sheet
# carries the club's standard 3 x 10 - supersets 10 of each, single-side moves
# 10 each side - and says to follow the screen. Single-side moves log the left
# and right sides separately ("sides"), as the trainer guides ask.
# Lower follows the trainer guide dated 29 December 2026.
# ---------------------------------------------------------------------------
_P5_TIMING = ["Coaches set up all six pods", "6 working pods", "Core demo · 90 sec",
              "Core finisher · 4 min"]
_SIDES = {"sides": True, "machines": ["Left", "Right"]}
_P5_FOCUS = ["Follow the class screen for sets, reps and timings",
             "Supersets: both moves each round", "Single-side moves: both sides",
             "Technique before load"]
_P5_BLOCK = {"label": "Program #5", "weeks": 6, "sets": 3}
_P5_INSTRUCTIONS = ["Record your completed reps and weights at each pod.",
                    "Progress the weight only while your form stays controlled.",
                    "Stop any movement that causes pain and ask your coach for an alternative."]
_P5_CORE_PROTOCOL = "8 × 30 sec"
_P5_CORE_CUE = "Brace, breathe and maintain control; reduce range or load if form deteriorates."


def _p5_core(exercise_id: str, moves: list) -> dict:
    """`moves` are names, or (name, cue) where the guide gives a cue per move."""
    items = [{"name": m, "detail": "30 sec", "cue": _P5_CORE_CUE} if isinstance(m, str)
             else {"name": m[0], "detail": "30 sec", "cue": m[1]} for m in moves]
    return {"pod": 7, "exercise_id": exercise_id, "exercise_name": "Core Finisher", "label": "Finisher",
            "track": "done", "finisher": True, "protocol": _P5_CORE_PROTOCOL, "items": items}


LOWER_P5_SESSION = {
    "id": "sess_lower_p5", "program_id": "prog_8wk", "day": "tuesday", "title": "Lower Body",
    "focus": "Program #5 · Lower-Body Strength",
    "block": _P5_BLOCK, "timing": _P5_TIMING, "focus_points": _P5_FOCUS,
    "instructions": _P5_INSTRUCTIONS,
    "pods": [
        # Exercise ids are unchanged from the first version of this sheet, so a
        # set logged before the guide was revised still counts as that exercise.
        {"pod": 1, "exercise_id": "ex_p5_hip_thrust", "exercise_name": "Barbell Hip Thrust",
         "track": "sets", "sets": 3, "reps": "10",
         "notes": "Equipment: hip thrust station; stable bench, barbell, pad, plates.\n"
                  "Drive through your heels; ribs down.\nSqueeze your glutes; lower slowly."},
        {"pod": 2, "exercise_id": "ex_p5_goblet_legext",
         "exercise_name": "Heel-Elevated Goblet Squat + Weighted Ab Leg Extension (Superset)",
         "track": "sets", "sets": 3, "reps": "10 each",
         "machines": ["Heel-Elevated Goblet Squat", "Weighted Ab Leg Extension"],
         "notes": "Equipment: heel wedges, dumbbells, mats. No leg extension machine.\n"
                  "Squat: chest up; knees track your toes.\n"
                  "Extensions: brace and keep your lower back supported; use a manageable load."},
        {"pod": 3, "exercise_id": "ex_p5_bulgarian", "exercise_name": "Bulgarian Split Squat (Rear Foot Elevated)",
         "track": "sets", "sets": 3, "reps": "10 each leg", **_SIDES,
         "notes": "Equipment: benches + dumbbells.\n"
                  "Rear foot on the bench; front foot planted.\n"
                  "Lower slowly; drive through your front leg."},
        {"pod": 4, "exercise_id": "ex_p5_sl_rdl", "exercise_name": "Split-Stance Single-Leg RDL",
         "track": "sets", "sets": 3, "reps": "10 each leg", **_SIDES,
         "notes": "Equipment: dumbbells; on the track.\n"
                  "Stagger your stance; hinge at the hips.\nNeutral spine; pelvis level."},
        {"pod": 5, "exercise_id": "ex_p5_trapbar_deadlift", "exercise_name": "Trap-Bar Deadlift",
         "track": "sets", "sets": 3, "reps": "10",
         "notes": "Equipment: trap bar, plates, collars; edge of the track.\n"
                  "Brace; drive through both feet.\nReset each rep; lower with control."},
        {"pod": 6, "exercise_id": "ex_p5_sl_calf", "exercise_name": "Single-Leg Calf Raise",
         "track": "sets", "sets": 3, "reps": "10 each leg", **_SIDES,
         "notes": "Equipment: on the track; stable support; optional dumbbell.\n"
                  "Full range; pause at the top.\nLower slowly; no bouncing."},
        _p5_core("ex_p5_core_lower", [
            ("Dead Bugs", "Brace; opposite arm and leg extend; back supported."),
            ("Reverse Crunches", "Curl the pelvis gently; avoid swinging."),
            ("Straight-Leg Raises", "Lower only as far as trunk control allows."),
            ("Flutter Kicks", "Small controlled kicks; ribs down."),
            ("Heel Taps", "Reach side to side with control."),
            ("Alternating V-Ups", "Reach opposite hand to foot; avoid momentum."),
            ("Scissor Kicks", "Alternate legs; keep your lower back supported."),
            ("Hollow Hold", "Brace and breathe; bend your knees to make it easier."),
        ]),
    ],
}

UPPER_P5_SESSION = {
    "id": "sess_upper_p5", "program_id": "prog_8wk", "day": "thursday", "title": "Upper Body",
    "focus": "Program #5 · Upper-Body Strength",
    "block": _P5_BLOCK, "timing": _P5_TIMING, "focus_points": _P5_FOCUS,
    "instructions": _P5_INSTRUCTIONS,
    "pods": [
        {"pod": 1, "exercise_id": "ex_p5_bench", "exercise_name": "Barbell Bench Press",
         "track": "sets", "sets": 3, "reps": "10",
         "notes": "Equipment: flat bench, barbell, rack, collars.\n"
                  "Feet planted; shoulder blades back.\nLower under control.\n"
                  "Use a spotter or safeties."},
        {"pod": 2, "exercise_id": "ex_p5_row_crunch",
         "exercise_name": "Seated Cable Row + Kneeling Cable Ab Crunch (Superset)",
         "track": "sets", "sets": 3, "reps": "10 each",
         "machines": ["Seated Cable Row", "Kneeling Cable Ab Crunch"],
         "notes": "Equipment: low cable row and high pulley with rope.\n"
                  "Row: chest tall, elbows back.\n"
                  "Crunch: ribs toward pelvis; avoid pulling with your arms."},
        {"pod": 3, "exercise_id": "ex_p5_arnold", "exercise_name": "Arnold Press",
         "track": "sets", "sets": 3, "reps": "10",
         "notes": "Equipment: dumbbells, seated bench.\n"
                  "Brace your core; rotate smoothly.\nPress without arching your back."},
        {"pod": 4, "exercise_id": "ex_p5_fly_skull",
         "exercise_name": "Flat Bench Chest Fly + DB Skull Crushers (Superset)",
         "track": "sets", "sets": 3, "reps": "10 each",
         "machines": ["Flat Bench Chest Fly", "DB Skull Crushers"],
         "notes": "Equipment: flat bench and two suitable dumbbell loads.\n"
                  "Fly: soft elbows, comfortable depth.\n"
                  "Crushers: upper arms steady; bend at the elbows."},
        {"pod": 5, "exercise_id": "ex_p5_curl_ext",
         "exercise_name": "Alternating Isometric Bicep Curl + Cable Tricep Extension (Superset)",
         "track": "sets", "sets": 3, "reps": "10 each",
         "machines": ["Alternating Isometric Bicep Curl", "Cable Tricep Extension"],
         "notes": "Equipment: dumbbells and high cable with rope.\n"
                  "Curls: hold the opposite arm steady; no swinging.\n"
                  "Extensions: elbows pinned, full controlled range."},
        {"pod": 6, "exercise_id": "ex_p5_kb_row", "exercise_name": "Alternating Bent-Over Kettlebell Row",
         "track": "sets", "sets": 3, "reps": "10 each arm", **_SIDES,
         "notes": "Equipment: pair of kettlebells.\n"
                  "Hinge and brace; keep your hips square.\nPull your elbow toward your hip."},
        _p5_core("ex_p5_core_upper", ["Weighted Sit-Ups", "Russian Twists", "Plank Shoulder Taps",
                                      "Bicycle Crunches", "Dumbbell Toe Touches", "Plank Up-Downs",
                                      "Cross-Body Mountain Climbers", "High Plank"]),
    ],
}

STRENGTH_P5_SESSIONS = (LOWER_P5_SESSION, UPPER_P5_SESSION)

# Every Upper/Lower sheet the club has, whichever one is currently on the wall.
_ALL_STRENGTH_SESSIONS = (LOWER_BODY_SESSION, UPPER_BODY_SESSION) + \
    STRENGTH_P1_SESSIONS + STRENGTH_P2_SESSIONS + STRENGTH_P4_SESSIONS + STRENGTH_P5_SESSIONS


# ---- Hybrid Program 02 --------------------------------------------------------
# Same 41-minute AMRAP as Program 01 - four 8-minute pods, a one-minute
# changeover - but six members per pod work in three pairs: partners swap after
# the exercise sequence, and with one recovery machine per pod the resting
# partners recover beside it.
_HYBRID_P2_SETUP = "4 working pods · 6 people per pod · 3 pairs"
_HYBRID_P2_INSTRUCTIONS = _AMRAP_INSTRUCTIONS + [
    "Work in pairs: partners swap after the exercise sequence.",
    "One recovery machine per pod - share it; the other partners recover beside the pod.",
]

HYBRID_CONDITIONING_SESSION = {
    "id": "sess_hybrid_conditioning", "program_id": "prog_hybrid", "category": "hybrid", "day": "flex",
    "title": "Hybrid Conditioning", "focus": "Program 02 · Conditioning AMRAP", "format": "amrap",
    "timing": _AMRAP_TIMING, "total_minutes": 41, "setup": _HYBRID_P2_SETUP,
    "instructions": _HYBRID_P2_INSTRUCTIONS,
    "pods": [
        {"pod": 1, "exercise_id": "ex_hcond_p1", "exercise_name": "Flutter Kicks + Leg Raises",
         "track": "rounds", "active_recovery": "Treadmill", "equipment": "Mats",
         "items": [
             {"name": "Flutter Kicks", "detail": "× 10 each side",
              "cue": "Ribs down, small kicks; raise your legs if your back arches."},
             {"name": "Leg Raises", "detail": "× 10",
              "cue": "Lower slowly and keep your back controlled; bend your knees to scale."}]},
        {"pod": 2, "exercise_id": "ex_hcond_p2", "exercise_name": "Assisted Pistol Squats + Assisted Chin Pull-Ups",
         "track": "rounds", "active_recovery": "Ski Erg", "equipment": "TRX Straps",
         "items": [
             {"name": "Assisted Pistol Squats", "detail": "× 10",
              "cue": "Sit back with your knee following your toes; use the straps and a smaller depth."},
             {"name": "Assisted Chin Pull-Ups", "detail": "× 10",
              "cue": "Feet-supported on the TRX; pull your elbows down and lower slowly."}]},
        {"pod": 3, "exercise_id": "ex_hcond_p3", "exercise_name": "KB Front Squat + Around the Worlds, Pass-Throughs",
         "track": "rounds", "active_recovery": "Row Erg", "equipment": "Light kettlebells",
         "items": [
             {"name": "Front Squat + Around the Worlds", "detail": "× 10",
              "cue": "Squat, stand, then pass the bell around your waist; alternate direction."},
             {"name": "Pass-Throughs", "detail": "× 10",
              "cue": "Small hinge, controlled figure-eight between your legs; no throwing."}]},
        {"pod": 4, "exercise_id": "ex_hcond_p4", "exercise_name": "Single-Leg Drinking Birds + Side Bends",
         "track": "rounds", "active_recovery": "Assault Bike", "equipment": "Light dumbbells",
         "items": [
             {"name": "Single-Leg Drinking Birds", "detail": "× 10",
              "cue": "Hips back, back long, hips square; use a kickstand to scale."},
             {"name": "Dumbbell Side Bends", "detail": "× 10",
              "cue": "One weight at one side, small bend, no twisting; share reps between sides."}]},
    ],
}

HYBRID_POWER_P2_SESSION = {
    "id": "sess_hybrid_power_p2", "program_id": "prog_hybrid", "category": "hybrid", "day": "flex",
    "title": "Hybrid Power", "focus": "Program 02 · Power AMRAP", "format": "amrap",
    "timing": _AMRAP_TIMING, "total_minutes": 41, "setup": _HYBRID_P2_SETUP,
    "instructions": _HYBRID_P2_INSTRUCTIONS,
    "pods": [
        {"pod": 1, "exercise_id": "ex_hpow2_p1", "exercise_name": "Box Jumps + Dumbbell Burpee Thrusters",
         "track": "rounds", "active_recovery": "Treadmill", "equipment": "Boxes + dumbbells",
         "items": [
             {"name": "Box Jumps", "detail": "× 5",
              "cue": "Soft, balanced landing; stand tall, step down. Scale to step-ups."},
             {"name": "Dumbbell Burpee + Thruster", "detail": "× 5",
              "cue": "Brace, feet in, weights to shoulders, squat then press; step to scale."}]},
        {"pod": 2, "exercise_id": "ex_hpow2_p2", "exercise_name": "Barbell High Pulls + Barbell Rows",
         "track": "rounds", "active_recovery": "Ski Erg", "equipment": "Light barbells with collars",
         "items": [
             {"name": "Barbell High Pull", "detail": "× 10",
              "cue": "Start above the knees, drive your hips, keep the bar close; use a light load."},
             {"name": "Barbell Rows", "detail": "× 10",
              "cue": "Hold the hinge and pull to your lower ribs; keep your torso still, lower slowly."}]},
        {"pod": 3, "exercise_id": "ex_hpow2_p3", "exercise_name": "KB Snatches + Glute Bridge Chest Press",
         "track": "rounds", "active_recovery": "Row Erg", "equipment": "Kettlebells + mats",
         "items": [
             {"name": "Kettlebell Snatch", "detail": "× 10 (5 per side)",
              "cue": "Hip drive, bell close, smooth overhead finish; your coach can teach a swing first."},
             {"name": "Glute Bridge + Chest Press", "detail": "× 10",
              "cue": "Secure two-hand grip; lift hips, press and return, lower hips; ribs down."}]},
        {"pod": 4, "exercise_id": "ex_hpow2_p4", "exercise_name": "Band Good Mornings, Pull-Aparts + Shoulder Rotations",
         "track": "rounds", "active_recovery": "Bike", "equipment": "Elastic bands",
         "items": [
             {"name": "Good Mornings", "detail": "× 10",
              "cue": "Band across the shoulders, not the neck; soft knees, hinge your hips back."},
             {"name": "Pull-Aparts", "detail": "× 10", "cue": "No rib flare."},
             {"name": "Shoulder Rotations", "detail": "× 10",
              "cue": "Elbows tucked at 90 degrees; turn your forearms out gently."}]},
    ],
}

HYBRID_P2_SESSIONS = (HYBRID_CONDITIONING_SESSION, HYBRID_POWER_P2_SESSION)

HYBRID_SESSIONS = (HYBRID_CORE_SESSION, HYBRID_POWER_SESSION, HYBRID_X_SESSION) + HYBRID_P2_SESSIONS


# ============================ Youth Program ============================
# A seven-day week for under-18 athletes: two strength days, two runs, one
# conditioning day and two rest days. Rest is part of the plan, not a gap in it,
# which is why the week below lists all seven days rather than only the sessions.
#
# The exercises inside the two strength days are the coaches' own and are added
# to YOUTH_STRENGTH_PODS when they hand them over; until then those sessions
# show their focus and the app says the exercises are coming from the coach.
YOUTH_PROGRAM_ID = "prog_youth"

YOUTH_STRENGTH_1_PODS: list[dict] = []
YOUTH_STRENGTH_2_PODS: list[dict] = []


def _youth_run(pod_id: str, name: str, target: str, cues: list[str]) -> dict:
    """A run or conditioning piece: logged as time, not sets and reps."""
    return {"pod": 1, "exercise_id": pod_id, "exercise_name": name, "track": "time",
            "target_label": target, "notes": "\n".join(cues)}


YOUTH_SESSIONS = [
    {"id": "sess_youth_strength_1", "day": "monday", "title": "Strength 1",
     "subtitle": "Full body, lower-body focus", "category": "youth",
     "focus": "Squat • Hinge • Single-leg • Push/Pull • Core",
     "summary": "Squat, hip hinge, single-leg strength, upper-body push/pull and core.",
     "duration_label": "40–50 min", "pods": YOUTH_STRENGTH_1_PODS},

    {"id": "sess_youth_run_1", "day": "tuesday", "title": "Run 1",
     "subtitle": "Easy aerobic run", "category": "youth",
     "focus": "Easy aerobic",
     "summary": "Comfortable pace where they can hold a conversation. Run/walk for beginners.",
     "duration_label": "15–25 min",
     "pods": [_youth_run("ex_youth_run_easy", "Easy run", "15–25 min", [
         "Conversation pace the whole way - if you cannot talk, slow down.",
         "New to running? Run one minute, walk one minute, and repeat.",
     ])]},

    {"id": "sess_youth_conditioning", "day": "wednesday", "title": "Conditioning",
     "subtitle": "Machines and light sled", "category": "youth",
     "focus": "Bike • Row • Ski • Sled",
     "summary": "Bike, row, ski and light sled work. Controlled efforts with recovery between rounds.",
     "duration_label": "30–40 min",
     "pods": [_youth_run("ex_youth_conditioning", "Conditioning rounds", "30–40 min", [
         "Controlled efforts, not sprints: you should recover between rounds.",
         "Keep the sled light and the positions strong.",
     ])]},

    {"id": "sess_youth_strength_2", "day": "thursday", "title": "Strength 2",
     "subtitle": "Full body, upper-body focus", "category": "youth",
     "focus": "Push/Pull • Single-leg • Glutes • Hamstrings • Calves • Core",
     "summary": "Upper-body push/pull, single-leg control, glutes, hamstrings, calves and core.",
     "duration_label": "40–50 min", "pods": YOUTH_STRENGTH_2_PODS},

    {"id": "sess_youth_run_2", "day": "saturday", "title": "Run 2",
     "subtitle": "Technique and intervals", "category": "youth",
     "focus": "Drills • Short efforts",
     "summary": "Warm-up, running drills and short controlled efforts with walking recovery.",
     "duration_label": "20–30 min",
     "pods": [_youth_run("ex_youth_run_intervals", "Drills and intervals", "20–30 min", [
         "Warm up first, then drills: A-skips, high knees, heel flicks.",
         "Short efforts with a walk back between each one.",
     ])]},
]

YOUTH_REST_DAYS = {
    "friday": "Time off structured training.",
    "sunday": "Recover before the next week.",
}

YOUTH_SCHEDULE = [{"day": s["day"], "session_id": s["id"]} for s in YOUTH_SESSIONS]


def youth_week() -> list[dict]:
    """All seven days in order, rest days included."""
    by_day = {s["day"]: s for s in YOUTH_SESSIONS}
    week = []
    for day in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"):
        s = by_day.get(day)
        if s:
            week.append({"day": day, "rest": False, "session_id": s["id"], "title": s["title"],
                         "subtitle": s["subtitle"], "summary": s["summary"],
                         "duration_label": s["duration_label"],
                         "has_exercises": bool(s["pods"])})
        else:
            week.append({"day": day, "rest": True, "session_id": None, "title": "Rest",
                         "subtitle": None, "summary": YOUTH_REST_DAYS[day],
                         "duration_label": None, "has_exercises": False})
    return week
