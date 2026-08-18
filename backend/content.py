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
