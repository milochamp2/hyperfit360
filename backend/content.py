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
# ---- Recovery daily readiness (per PDF) ---------------------------------
RECOVERY_ACTIVITIES = [
    {"key": "cold_plunge", "name": "Cold Plunge", "icon": "snow-outline", "accent": "#38BDF8"},
    {"key": "sauna", "name": "Sauna", "icon": "bonfire-outline", "accent": "#F87171"},
    {"key": "mobility", "name": "Mobility", "icon": "body-outline", "accent": "#A3E635"},
    {"key": "hot_plunge", "name": "Hot Plunge", "icon": "flame-outline", "accent": "#FB923C"},
    {"key": "recovery_boots", "name": "Recovery Boots", "icon": "walk-outline", "accent": "#22E4E4"},
    {"key": "rest_day", "name": "Rest Day", "icon": "moon-outline", "accent": "#9AA5B1"},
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
]

PARTNER_FILTERS = ["all", "osteo", "nutrition", "coaching"]

