"""Free-weight and bodyweight movements, each one on its own.

The club's boards pair movements into supersets and couplets - "Bicycle Abs +
Russian Twists", "Sled Push & Pull" - and those pod names became library
entries, so a member building their own program was offered two exercises in one
choice and could not pick either alone.

The pods stay as they are: that is how the sessions are written, and members
have logged against them. What was missing is the individual movements, so this
is them. Everything here appears in exactly one combination on a board and
nowhere else in the library.

Machine work lives in machines.py. These are the ones needing a kettlebell, a
band, a sled or nothing at all.
"""


def _m(mid, name, muscles, sets, reps, rest, setup, perform, cue, avoid,
       per_side=False, level="beginner"):
    return {
        "id": mid, "name": name, "category": "free", "muscles": muscles,
        "level": level, "sets": sets, "reps": reps, "rest_sec": rest,
        "setup": setup, "perform": perform, "cue": cue, "avoid": avoid,
        "per_side": per_side,
    }


MOVEMENTS = [
    # ---- core ------------------------------------------------------------
    _m("bicycle_abs", "Bicycle Abs", ["Abdominals", "Obliques"], 3, "20-30", 45,
       "On your back, hands light behind the head, lower back flat to the floor.",
       "Bring one knee in and rotate the opposite shoulder towards it, then swap. "
       "Move at a pace you can control rather than racing.",
       "Turn through the ribs, not the neck.",
       "Pulling on the head, or letting the lower back arch off the floor."),
    _m("russian_twist", "Russian Twists", ["Obliques", "Abdominals"], 3, "20-30", 45,
       "Sit with knees bent and heels light on the floor, leaning back to a strong "
       "position you can hold. A weight at the chest if you want load.",
       "Rotate the shoulders side to side, keeping the chest tall. Touch the floor "
       "beside the hip only if your back stays straight.",
       "Rotate your ribs, not just your arms.",
       "Rounding the back, or swinging the arms while the torso stays still."),
    _m("crunches", "Crunches", ["Abdominals"], 3, "15-25", 45,
       "On your back, knees bent, feet flat, hands across the chest or light at the head.",
       "Lift the shoulder blades just off the floor, pause, then lower under control.",
       "Short range, slow down.",
       "Yanking the neck, or using momentum to bounce off the floor."),
    _m("windscreen_wipers", "Windscreen Wipers", ["Obliques", "Abdominals"], 3, "10-16", 60,
       "On your back, arms out wide for support, legs lifted with knees bent.",
       "Lower the knees to one side, stop before the opposite shoulder lifts, and "
       "bring them back through the middle to the other side.",
       "Keep both shoulders down.",
       "Letting the legs drop, or going further than your shoulders allow.",
       level="intermediate"),
    _m("squat_pulses", "Squat Pulses", ["Quadriceps", "Glutes"], 3, "20-40 sec", 45,
       "Stand in your squat stance and lower to a position you can hold.",
       "Make small rises and falls without standing all the way up. Keep the chest "
       "up and the weight through the whole foot.",
       "Small range, constant tension.",
       "Standing up between pulses, or letting the knees fall inward."),

    # ---- power and conditioning ------------------------------------------
    _m("goblet_squat", "Goblet Squat", ["Quadriceps", "Glutes"], 3, "8-12", 90,
       "Hold a kettlebell or dumbbell at the chest, elbows tucked, feet about "
       "shoulder-width.",
       "Sit down between the hips, keeping the chest tall and the weight close. "
       "Drive through the whole foot to stand.",
       "Elbows inside the knees at the bottom.",
       "Letting the weight pull you forward, or heels lifting."),
    _m("reverse_lunge", "Reverse Lunges", ["Quadriceps", "Glutes"], 3, "8-12", 75,
       "Stand tall, feet hip-width, weights at the sides or nothing at all.",
       "Step one foot back and lower until the back knee is just off the floor. "
       "Push through the front foot to return.",
       "Step back, stand tall. Front foot does the work.",
       "Short steps that drive the front knee forward, or leaning over the front leg.",
       per_side=True),
    _m("thrusters", "Thrusters", ["Quadriceps", "Glutes", "Deltoids"], 3, "8-12", 90,
       "Weights at the shoulders, elbows up, feet about shoulder-width.",
       "Squat, then drive up and press the weight overhead in one movement. Bring "
       "it back to the shoulders before the next rep.",
       "One movement, legs into arms.",
       "Pressing after the legs have finished, or arching the back overhead.",
       level="intermediate"),
    _m("ground_to_overhead", "Ground-to-Overhead", ["Full body"], 3, "6-10", 90,
       "A dumbbell or kettlebell on the floor between your feet.",
       "Lift it from the floor and get it overhead in whatever way you have been "
       "coached, then return it under control.",
       "Hips and legs move the weight; arms finish it.",
       "Rounding the back off the floor, or dropping the weight from overhead.",
       level="intermediate"),
    _m("kb_swing_single", "Kettlebell Swing", ["Glutes", "Hamstrings"], 3, "12-20", 75,
       "Kettlebell on the floor a step in front, feet about shoulder-width.",
       "Hinge at the hips, hike the bell back, then snap the hips forward to float "
       "it to chest height. Let it swing back and repeat.",
       "It is a hinge, not a squat, and not a lift with the arms.",
       "Squatting the bell up, or lifting it with the shoulders."),
    _m("band_jumps", "Band Jumps", ["Quadriceps", "Glutes", "Calves"], 3, "10-20", 60,
       "A band set so it adds resistance without pulling you off balance.",
       "Jump against the band's resistance and land soft, absorbing through the hips "
       "and knees. Reset between reps.",
       "Land quietly.",
       "Stiff landings, or a band so heavy your landing collapses."),
    _m("band_rows", "Band Rows", ["Lats", "Rhomboids", "Middle trapezius"], 3, "12-20", 60,
       "Band anchored at about chest height, step back until there is tension.",
       "Pull the handles to the sides of the ribs, elbows back, then return under "
       "control.",
       "Elbows back, chest quiet.",
       "Shrugging, or leaning back to move the band."),
    _m("sled_push", "Sled Push", ["Quadriceps", "Glutes", "Calves"], 4, "15-20 m", 90,
       "Load the sled so you can keep moving for the whole distance.",
       "Hands on the uprights, body on a straight lean, and drive with short "
       "powerful steps.",
       "Keep moving; do not stall.",
       "Loading it so heavy the whole thing becomes a stop-start grind."),
    _m("sled_pull", "Sled Pull", ["Hamstrings", "Glutes", "Lats"], 4, "15-20 m", 90,
       "Strap or handles in both hands, facing the sled, with tension on before you start.",
       "Walk backwards with low steps, keeping the hips down and the arms working.",
       "Stay low and keep the tension on.",
       "Standing tall and pulling with the arms alone."),
    _m("trx_single_leg_squat", "TRX Single-Leg Squat", ["Quadriceps", "Glutes"], 3, "6-10", 75,
       "TRX straps at mid-length, holding a handle in each hand, standing on one leg.",
       "Sit back and down on the standing leg, using the straps only as much as you "
       "need, then drive back up.",
       "The straps assist; the leg lifts.",
       "Hauling yourself up with the arms, or the standing knee falling inward.",
       per_side=True, level="intermediate"),

    # ---- shoulders, as their own movements -------------------------------
    _m("lateral_raise", "Lateral Raise", ["Middle deltoid"], 3, "12-15", 60,
       "A dumbbell in each hand, standing tall, elbows softly bent.",
       "Raise the arms out to the sides to about shoulder height, then lower slowly.",
       "Lead with the elbows; keep the neck relaxed.",
       "Swinging the weight up, or shrugging the shoulders to the ears."),
    _m("front_raise", "Front Raise", ["Anterior deltoid"], 3, "12-15", 60,
       "A dumbbell in each hand in front of the thighs, standing tall.",
       "Raise the arms forward to about shoulder height, then lower under control.",
       "Ribs down; no swing from the hips.",
       "Leaning back to start the lift, or going higher than is comfortable."),
]


def movement_doc(m: dict) -> dict:
    """The same shape machines.py produces, minus a machine.

    Sharing the shape means the picker's exercise sheet renders these with no
    special case - the machine name is simply absent.
    """
    return {
        "id": f"ex_{m['id']}",
        "name": m["name"],
        "category": m["category"],
        "cues": f"{m['cue']}\n{m['perform']}",
        "video": None,
        "alternatives": [],
        "machine_id": None,
        "machine_name": None,
        "load_convention": None,
        "muscles": m["muscles"],
        "level": m["level"],
        "default_sets": m["sets"],
        "default_reps": m["reps"],
        "rest_sec": m["rest_sec"],
        "setup": m["setup"],
        "perform": m["perform"],
        "avoid": m["avoid"],
        "per_side": m["per_side"],
        "needs_check": None,
        "verified": True,
    }


MOVEMENT_DOCS = [movement_doc(m) for m in MOVEMENTS]
