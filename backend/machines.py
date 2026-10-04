"""The club's machines, and every exercise they support.

Transcribed from the machine library prepared for Hyperfit Mitcham on
3 October 2026: eight photographed machines and fifty-nine exercise records.
This is the floor, not the boards - the club's own programs stay in content.py.
A member picks from these when they build their own program.

Two things in the source document are rules, not decoration, and are honoured
here rather than flattened away:

* **Conditional exercises.** Several records only work if a particular
  attachment exists, or if the manufacturer permits one-armed use. The document
  is explicit that these "stay hidden until equipment compatibility is
  confirmed". So they carry `needs_check`, and the member picker leaves them out
  until a coach has confirmed the machine on the floor.

* **Load conventions.** A stack number, a Smith bar and a dual cable do not
  mean the same thing, and adding them together is meaningless. Each machine
  records how its load should be read, so a member's history compares like with
  like.

Levels are the document's own: beginner exercises are available after
induction; intermediate ones are flagged for a coach to introduce.
"""

# How the weight on a given machine should be read and recorded.
LOAD_SELECTORISED = "Record the displayed stack value for this machine."
LOAD_DUAL_CABLE = "Record each side separately; two stacks are not one load."
LOAD_SMITH = "Record the plates added across both sides; bar resistance is stored separately."

MACHINES = [
    {"id": "M01", "name": "Seated rowing machine", "uses": ["Horizontal pull"],
     "load": LOAD_SELECTORISED,
     "setup": "Adjust the seat so the handles meet the lower chest or upper abdomen. "
              "Plant both feet and brace the trunk.",
     "confirm": "Handle orientations, whether the arms move independently, and the "
                "seat adjustment range."},
    {"id": "M02", "name": "Smith machine",
     "uses": ["Squat", "Hip hinge", "Press", "Calf raise"],
     "load": LOAD_SMITH,
     "setup": "A coach demonstrates the hook rotation and safety stops. Set the stops "
              "just below the planned lowest bar position and test them with an "
              "unloaded bar before adding plates.",
     "confirm": "Effective bar starting resistance - do not assume 20 kg. Bench "
                "stability, rail clearance, collars and stop operation."},
    {"id": "M03", "name": "Adjustable cable functional trainer",
     "uses": ["Push", "Pull", "Arms", "Shoulders", "Hips", "Core"],
     "load": LOAD_DUAL_CABLE,
     "setup": "Select a light starting load, adjust the pulley to the exercise height "
              "and lock the trolley. Check the carabiner is closed and the handle is "
              "rated for the machine.",
     "confirm": "Pulley travel, available attachments and each stack increment."},
    {"id": "M04", "name": "Seated leg curl and leg extension",
     "uses": ["Knee extension", "Knee flexion"],
     "load": LOAD_SELECTORISED,
     "setup": "Choose curl or extension mode while the stack is resting. Adjust the "
              "backrest so the knee joint lines up with the machine pivot.",
     "confirm": "The conversion lever, start-angle settings, and whether unilateral "
                "use is permitted."},
    {"id": "M05", "name": "Nautilus Impact seated leg press", "uses": ["Lower body press"],
     "load": LOAD_SELECTORISED,
     "setup": "Set a start position where both feet sit fully on the platform and the "
              "pelvis stays against the pad. Take the handles, hip-to-shoulder-width "
              "stance.",
     "confirm": "The exact model and start-position adjustment. Manufacturer "
                "permission before any single-leg or calf-press work."},
    {"id": "M06", "name": "Biceps curl and triceps press",
     "uses": ["Elbow flexion", "Elbow extension"],
     "load": LOAD_SELECTORISED,
     "setup": "Change the lever to the desired mode with the stack resting. Adjust the "
              "seat so the upper arms rest on the support and the elbows align with "
              "the lever pivot.",
     "confirm": "The intended grips and mode conversion."},
    {"id": "M07", "name": "Pectoral fly and rear deltoid", "uses": ["Chest fly", "Reverse fly"],
     "load": LOAD_SELECTORISED,
     "setup": "Select the start position with the stack resting. Adjust the seat so the "
              "handles and upper arms sit around, or slightly below, the shoulders.",
     "confirm": "The reverse-fly conversion, grip options and lever stops."},
    {"id": "M08", "name": "Lat pulldown and seated cable row",
     "uses": ["Vertical pull", "Horizontal pull"],
     "load": LOAD_SELECTORISED,
     "setup": "Select the high-pulley pulldown or low-pulley row station and attach a "
              "compatible handle securely. Set the thigh restraint for pulldowns.",
     "confirm": "Bar and handle inventory, low-pulley access and foot supports."},
]


def _ex(eid, machine, name, muscles, level, sets, reps, rest, setup, perform,
        cue, avoid, needs_check=None, per_side=False):
    """One exercise record, in the shape the app stores exercises in."""
    return {
        "id": eid, "machine_id": machine, "name": name, "muscles": muscles,
        "level": level, "sets": sets, "reps": reps, "rest_sec": rest,
        "setup": setup, "perform": perform, "cue": cue, "avoid": avoid,
        "per_side": per_side,
        # Present means: hidden from the member picker until a coach confirms it.
        "needs_check": needs_check,
    }


_ROW_AVOID = "Rocking backwards, shrugging, overpulling or dropping the stack."
_SM_SQUAT_AVOID = "Feet too far forward for control, heels lifting, bouncing or losing trunk position."
_SM_HINGE_AVOID = "Turning it into a squat, chasing the floor, rounding or leaning back at the top."
_SM_PRESS_AVOID = "Bar towards the neck, flared elbows, bouncing or failing to test stops."
_LE_AVOID = "Kicking, lifting the hips, a roller across the feet or forcing a painful endpoint."
_LC_AVOID = "Arching, a loose thigh restraint or jerking the roller."
_LP_AVOID = "Knees collapsing inward, heels lifting, bouncing or rounding off the seat."
_BC_AVOID = "Leaning back, lifting the elbows or bouncing out of the bottom."
_TP_AVOID = "Pressing with the whole torso, bent wrists or snapping the elbows back."
_PF_AVOID = "Reaching too far back, shrugging or changing elbow angle to press."
_RF_AVOID = "Shrugging, lifting the chest or pulling too far behind."
_LD_AVOID = "Swinging, pulling behind the neck or leaning further back with each rep."
_CR_AVOID = "Rocking, locking the knees or excessive forward rounding."
# A functional trainer comes with D handles; these three do not come with it.
_ROPE = "A rope attachment is on the floor and rated for this trainer."
_ROPE_OR_BAR = "A rope or a rated straight cable bar is on the floor."
_CURL_BAR = "A rated straight or EZ cable bar is on the floor."
_CUFF = "A rated ankle cuff is available and the cable clears the other foot."

MACHINE_EXERCISES = [
    # ---- M01 Seated rowing machine ----------------------------------------
    _ex("ROW01", "M01", "Seated machine row", ["Lats", "Middle trapezius", "Rhomboids"],
        "beginner", 2, "8-12", 90,
        "Use the standard fitted grip with straight wrists and shoulders relaxed.",
        "Pull the elbows back beside the torso. Stop before the shoulders roll forward "
        "or the trunk rocks. Return to a comfortable forward reach.",
        "Elbows back, chest quiet. Pull in 1-2 seconds; return in 2.", _ROW_AVOID),
    _ex("ROW02", "M01", "Paused seated machine row", ["Lats", "Middle trapezius", "Rhomboids"],
        "beginner", 2, "8-12", 90,
        "As the seated machine row, with a lighter load.",
        "Hold the finish for 1 second on each rep.",
        "Pause with the shoulders relaxed. Pull 1-2 sec; hold 1; return 2.", _ROW_AVOID),
    _ex("ROW03", "M01", "Slow return seated machine row", ["Lats", "Middle trapezius", "Rhomboids"],
        "beginner", 2, "8-12", 90,
        "As the seated machine row, with the load reduced.",
        "Make every return last 3 seconds.",
        "Keep control all the way forward. Pull 1-2 sec; return 3.", _ROW_AVOID),
    _ex("ROW04", "M01", "Single arm machine row", ["Lats", "Middle trapezius", "Rhomboids"],
        "intermediate", 2, "10-12", 90,
        "As the seated machine row, one handle at a time.",
        "Keep the chest and pelvis square. Match the stronger side to the weaker side.",
        "Move the arm without rotating your body.", _ROW_AVOID,
        needs_check="Manufacturer permits unilateral use and the handle arrangement allows it.",
        per_side=True),

    # ---- M02 Smith machine -------------------------------------------------
    _ex("SM01", "M02", "Smith squat", ["Quadriceps", "Glutes"], "intermediate", 2, "8-12", 120,
        "Bar on the upper back muscle, not the neck. A stance that keeps the feet flat "
        "within this rail path.",
        "Brace, sit down between the hips and bend the knees along the toes. Descend "
        "only while in control, then stand smoothly.",
        "Whole foot planted; knees follow toes.", _SM_SQUAT_AVOID),
    _ex("SM02", "M02", "Paused Smith squat", ["Quadriceps", "Glutes"], "intermediate", 2, "8-10", 120,
        "As the Smith squat, with less weight.",
        "Pause 1 second at your controlled bottom position.",
        "Stay braced during the pause. Lower 2 sec; pause 1; stand 1-2.", _SM_SQUAT_AVOID),
    _ex("SM03", "M02", "Smith split squat", ["Quadriceps", "Glutes"], "intermediate", 2, "8-12", 90,
        "Bar on the upper back, staggered stance with both feet on the floor. Set stops "
        "for the lowered position.",
        "Lower the body vertically, bending both knees. Push through the front foot to "
        "stand. Complete one side, rerack, then switch.",
        "Keep the front foot heavy and the hips level.",
        "Standing on a tightrope, twisting, pushing mostly off the back foot.", per_side=True),
    _ex("SM04", "M02", "Smith Romanian deadlift", ["Hamstrings", "Glutes"], "intermediate", 2, "8-12", 120,
        "Stand with the bar near the upper thighs, shoulder-width overhand grip, softly "
        "bent knees.",
        "Push the hips back while the bar stays close. Stop when hamstring tension "
        "increases before the back rounds, then bring the hips forward to stand.",
        "Hips back; bar close; stand tall.", _SM_HINGE_AVOID),
    _ex("SM05", "M02", "Smith B stance Romanian deadlift", ["Hamstrings", "Glutes"],
        "intermediate", 2, "8-12", 120,
        "As the Smith Romanian deadlift, one foot slightly behind as a balance support.",
        "Keep most pressure through the front foot and the hips square. Use less weight "
        "than the bilateral lift.",
        "Front leg works; back foot balances.", _SM_HINGE_AVOID,
        needs_check="A coach has established a controlled bilateral hinge and checked rail alignment.",
        per_side=True),
    _ex("SM06", "M02", "Smith hip thrust", ["Glutes"], "intermediate", 2, "10-15", 120,
        "A secured bench under the shoulder blades, a bar pad over the hips, feet flat. "
        "Check bar and bench clearance throughout the arc.",
        "Lower the hips under control, then extend until the trunk is roughly level. "
        "Ribs down; stop before arching the lower back.",
        "Finish with glutes, not your lower back.",
        "A sliding bench, overextending, placing the bar on the abdomen.",
        needs_check="A suitable secured bench, bar pad, and coach confirmation of a safe setup."),
    _ex("SM07", "M02", "Smith flat bench press", ["Pectorals", "Triceps", "Anterior deltoids"],
        "intermediate", 2, "8-12", 120,
        "Secure a flat bench so the bar aligns with the mid chest. Feet planted, full "
        "grip, stops set so the bar cannot trap the chest or neck.",
        "Unrack, lower towards the mid chest within a comfortable shoulder range, then "
        "press up smoothly. Rerack deliberately after the last rep.",
        "Wrists over elbows; feet stay planted.", _SM_PRESS_AVOID,
        needs_check="A stable flat bench, a suitable rail path and correctly tested stops."),
    _ex("SM08", "M02", "Smith incline bench press", ["Pectorals", "Triceps", "Anterior deltoids"],
        "intermediate", 2, "8-12", 120,
        "As the Smith flat bench press, with a modest incline of 15-30 degrees and the "
        "bench repositioned so the bar aligns with the upper chest. Retest the stops.",
        "Press up without shrugging.",
        "Press up without shrugging.", _SM_PRESS_AVOID,
        needs_check="A stable adjustable bench with an incline setting and rail clearance."),
    _ex("SM09", "M02", "Smith seated shoulder press", ["Deltoids", "Triceps"],
        "intermediate", 2, "8-12", 120,
        "A supported upright bench, bar in front of the face, forearms roughly vertical, "
        "feet flat. Stops above the chest.",
        "Press overhead in the machine path without leaning the ribs back. Lower in "
        "front to a comfortable level; never behind the neck.",
        "Ribs down; press smoothly.",
        "Excessive back arch, bar behind the neck or forcing depth.",
        needs_check="A stable supported bench and sufficient overhead and rail clearance."),
    _ex("SM10", "M02", "Smith standing calf raise", ["Gastrocnemius", "Soleus"],
        "intermediate", 2, "12-20", 60,
        "Bar on the upper back, feet hip-width on the floor, light load, stops set for "
        "standing.",
        "Rise onto the balls of the feet, pause briefly, then lower the heels to the "
        "floor. Knees softly extended.",
        "Rise straight up; lower slowly.",
        "Bouncing, rolling the ankles out or using loose plates as a step."),

    # ---- M03 Adjustable cable functional trainer ---------------------------
    _ex("CA01", "M03", "Standing cable chest press", ["Pectorals", "Triceps", "Anterior deltoids"],
        "beginner", 2, "8-12", 90,
        "Two pulleys around chest height with D handles. Face away in a stable split stance.",
        "Press both hands forward, elbows below shoulder height. Return until the upper "
        "arms are comfortably beside the torso.",
        "Stay tall; press without leaning.",
        "Overarching, stepping forward mid-set or forcing the hands too far behind."),
    _ex("CA02", "M03", "Single arm cable chest press", ["Pectorals", "Triceps", "Core stabilisers"],
        "beginner", 2, "10-12", 75,
        "One chest-height pulley, facing away in a split stance.",
        "Press forward with one arm while keeping the trunk square. Return with control "
        "and change sides after completing the set.",
        "Keep your belt buckle facing forward.",
        "Twisting or using a very heavy load.", per_side=True),
    _ex("CA03", "M03", "Standing cable chest fly", ["Pectorals"], "beginner", 2, "12-15", 75,
        "Two D handles around chest height, facing away, elbows soft.",
        "Bring the hands together in a broad arc. Return until the upper arms are "
        "comfortably alongside the body. Maintain the elbow angle.",
        "Hug a wide barrel.",
        "Turning the fly into a press or overstretching behind the body."),
    _ex("CA04", "M03", "Low to high cable fly", ["Pectorals", "Anterior deltoids"],
        "beginner", 2, "12-15", 75,
        "Both pulleys low. Face away with a small split stance and soft elbows.",
        "Sweep the handles forward and slightly upward towards upper-chest height. "
        "Return on the same path without pulling the shoulders behind the body.",
        "Lift on a smooth diagonal.",
        "Shrugging, straightening the elbows or lifting above comfortable shoulder height."),
    _ex("CA05", "M03", "Standing single arm cable row", ["Lats", "Rhomboids", "Middle trapezius"],
        "beginner", 2, "10-12", 90,
        "Face one pulley around waist height in a stable split stance.",
        "Pull the handle to the side of the waist. Keep the trunk still; allow a "
        "controlled reach forward on the return.",
        "Elbow to hip; no body twist.",
        "Rotating, leaning back or shrugging.", per_side=True),
    _ex("CA06", "M03", "Half kneeling single arm cable pulldown", ["Lats", "Biceps"],
        "beginner", 2, "10-12", 90,
        "High pulley and a mat. Kneel facing the cable, working-side knee down, other "
        "foot planted.",
        "Pull the elbow down towards the side of the ribs. Let the arm return overhead "
        "without losing the rib position.",
        "Elbow down; torso tall.",
        "Leaning sideways or using a load that lifts you off the floor.", per_side=True),
    _ex("CA07", "M03", "Straight arm cable pulldown", ["Lats"], "beginner", 2, "12-15", 75,
        "High pulley with a rope or approved straight bar. Face the stack, soft knees, "
        "slight hip hinge.",
        "With a small fixed elbow bend, sweep the attachment towards the thighs, then "
        "return to a comfortable overhead reach.",
        "Move at the shoulders; keep the elbows quiet.",
        "Turning it into a triceps pressdown, arching the back or swinging.",
        needs_check=_ROPE_OR_BAR),
    _ex("CA08", "M03", "Cable face pull", ["Posterior deltoids", "Middle trapezius", "External rotators"],
        "beginner", 2, "12-15", 75,
        "A rope at roughly face height, standing facing it.",
        "Pull the rope towards the face, separating the hands alongside the cheeks. "
        "Neck relaxed; return slowly.",
        "Hands beside cheeks; shoulders relaxed.",
        "Pulling too low, jutting the chin or leaning back.", needs_check=_ROPE),
    _ex("CA09", "M03", "Single arm cable lateral raise", ["Middle deltoid"],
        "beginner", 2, "12-15", 75,
        "A low pulley beside the working arm. Cable clear of the body, elbow slightly bent.",
        "Raise the arm out and slightly forward to a comfortable height up to shoulder "
        "level. Lower slowly.",
        "Lead with the elbow; keep the neck soft.",
        "Shrugging, swinging or raising above a comfortable range.", per_side=True),
    _ex("CA10", "M03", "Cable biceps curl", ["Biceps", "Brachialis"], "beginner", 2, "10-15", 75,
        "Face a low pulley using an approved bar, palms up, elbows beside the ribs.",
        "Curl the bar towards the shoulders without moving the upper arms. Lower under "
        "control.",
        "Elbows stay home.",
        "Leaning back, bent wrists or shoulders swinging forward.", needs_check=_CURL_BAR),
    _ex("CA11", "M03", "Cable rope hammer curl", ["Brachialis", "Brachioradialis", "Biceps"],
        "beginner", 2, "10-15", 75,
        "Face a low pulley with a rope; thumbs up, elbows close to the sides.",
        "Bend the elbows to bring the rope towards the chest, then lower without "
        "changing wrist position.",
        "Thumbs up; no sway.",
        "Swinging or letting the elbows drift forward.", needs_check=_ROPE),
    _ex("CA12", "M03", "Cable triceps pressdown", ["Triceps"], "beginner", 2, "10-15", 75,
        "Face a high pulley with a rope or bar, elbows by the ribs, wrists straight.",
        "Straighten the elbows towards the thighs. Return by bending only the elbows "
        "while keeping the shoulders quiet.",
        "Pin the upper arms; move the forearms.",
        "Using bodyweight, flaring the elbows or snapping lockout.", needs_check=_ROPE_OR_BAR),
    _ex("CA13", "M03", "Cable overhead triceps extension", ["Triceps"], "intermediate", 2, "10-15", 75,
        "A rope at a high pulley. Face away in a split stance, lean forward slightly, "
        "hands above and behind the head within a comfortable shoulder position.",
        "Straighten the elbows forward and upward without arching. Return slowly, upper "
        "arms steady.",
        "Ribs down; elbows do the work.",
        "Overarching or forcing the shoulders into an uncomfortable angle.",
        needs_check=_ROPE),
    _ex("CA14", "M03", "Cable Pallof press", ["Obliques", "Abdominal stabilisers"],
        "beginner", 2, "8-12", 60,
        "A pulley at chest height. Stand sideways, feet stable, one handle in both hands "
        "at the sternum.",
        "Press the handle straight out, pause 2 seconds without rotating, then return to "
        "the chest. Repeat on the other side.",
        "Keep hips and shoulders square.",
        "Twisting, leaning away or choosing too much weight.", per_side=True),
    _ex("CA15", "M03", "Cable high to low woodchop", ["Obliques", "Abdominal muscles"],
        "intermediate", 2, "10-12", 75,
        "Side-on to a high pulley, one handle in both hands. Light load, stable stance.",
        "Move the handle diagonally towards the opposite hip, turning hips and upper "
        "body together with a small foot pivot. Return under control.",
        "Turn together; do not twist against a fixed lower back.",
        "Jerking, planting the feet rigidly during rotation or pulling only with the arms.", per_side=True),
    _ex("CA16", "M03", "Cable pull through", ["Glutes", "Hamstrings"], "intermediate", 2, "10-15", 90,
        "A rope on a low pulley. Face away, rope between the legs, stepping out far "
        "enough to keep light cable tension.",
        "Push the hips back with soft knees, then drive the hips forward to stand tall. "
        "Keep the spine steady.",
        "Hips back, then tall.",
        "Squatting, arching at the finish or being pulled off balance.", needs_check=_ROPE),
    _ex("CA17", "M03", "Cable glute kickback", ["Glutes"], "beginner", 2, "12-15", 75,
        "A rated ankle cuff on a low pulley. Face the stack, other hand on a fixed support.",
        "Move the cuffed leg a short distance backwards without arching or opening the "
        "hip. Return slowly.",
        "Small movement; square hips.",
        "Swinging, kicking too high or leaning through the lower back.",
        needs_check=_CUFF, per_side=True),
    _ex("CA18", "M03", "Cable hip abduction", ["Gluteus medius", "Gluteus minimus"],
        "beginner", 2, "12-15", 75,
        "An ankle cuff on the outside leg, low pulley. Stand side-on with a stable hand "
        "support and a clear cable path.",
        "Move the leg out to the side through a controlled short range. Toes mostly "
        "forward, pelvis level.",
        "Leg out; body still.",
        "Side-bending, rotating the toes up or dragging the cable over the other foot.",
        needs_check=_CUFF, per_side=True),

    # ---- M04 Seated leg curl and leg extension -----------------------------
    _ex("LE01", "M04", "Seated leg extension", ["Quadriceps"], "beginner", 2, "10-15", 75,
        "Extension mode. Roller on the lower shins above the ankles, hands on the handles.",
        "Straighten the knees smoothly through a comfortable range. Lower without the "
        "hips lifting or the stack slamming.",
        "Lift with the thighs; keep the seat contact.", _LE_AVOID),
    _ex("LC01", "M04", "Seated leg curl", ["Hamstrings"], "beginner", 2, "10-15", 75,
        "Curl mode. Roller behind the lower legs above the heels, thigh restraint secure "
        "without excessive pressure.",
        "Pull the heels down and back as the knees bend. Return slowly, pelvis against "
        "the seat.",
        "Curl the heels back; hips stay down.", _LC_AVOID),
    _ex("LE02", "M04", "Single leg extension", ["Quadriceps"], "intermediate", 2, "10-15", 75,
        "As the seated leg extension, with the load reduced and one leg on the roller.",
        "Keep both hips level. Match reps on both sides.",
        "One thigh works; hips stay square.", _LE_AVOID,
        needs_check="Manufacturer permits unilateral operation with secure pad contact.",
        per_side=True),
    _ex("LC02", "M04", "Single leg curl", ["Hamstrings"], "intermediate", 2, "10-15", 75,
        "As the seated leg curl, with the load reduced and one leg curling.",
        "Keep the thigh and lower-leg support secure. Match both sides.",
        "Move one heel; keep the hips still.", _LC_AVOID,
        needs_check="Manufacturer permits unilateral operation with secure restraint and roller contact.",
        per_side=True),
    _ex("LE03", "M04", "Paused leg extension", ["Quadriceps"], "beginner", 2, "10-15", 75,
        "As the seated leg extension, with a lighter load.",
        "Hold for 1 second near comfortable extension, without forcing the knee back.",
        "Squeeze, pause, lower. Extend 1-2 sec; hold 1; lower 2.", _LE_AVOID),
    _ex("LC03", "M04", "Paused leg curl", ["Hamstrings"], "beginner", 2, "10-15", 75,
        "As the seated leg curl.",
        "Pause 1 second in the comfortable curled position before returning.",
        "Hold the curl without lifting the hips.", _LC_AVOID),
    _ex("LE04", "M04", "Slow return leg extension", ["Quadriceps"], "beginner", 2, "10-15", 75,
        "As the seated leg extension, with a lighter load.",
        "Lower the roller for 3 seconds on each rep.",
        "Control the full lowering phase.", _LE_AVOID),
    _ex("LC04", "M04", "Slow return leg curl", ["Hamstrings"], "beginner", 2, "10-15", 75,
        "As the seated leg curl.",
        "Take 3 seconds to straighten the knees after each curl, keeping tension under "
        "control.",
        "Do not let the roller pull you back.", _LC_AVOID),

    # ---- M05 Nautilus Impact seated leg press ------------------------------
    _ex("LP01", "M05", "Seated leg press", ["Quadriceps", "Glutes"], "beginner", 2, "10-15", 120,
        "An even foot position with the toes at a comfortable slight outward angle.",
        "Press through the whole feet until the legs are comfortably extended without "
        "snapping the knees back. Bend the knees to return, stopping before the pelvis "
        "curls away from the pad.",
        "Whole foot pressure; pelvis stays planted.", _LP_AVOID),
    _ex("LP02", "M05", "Paused seated leg press", ["Quadriceps", "Glutes"], "beginner", 2, "10-15", 120,
        "As the seated leg press, with the load lowered.",
        "Pause 1 second in the controlled bottom position while the pelvis stays supported.",
        "Pause without relaxing into the pad.", _LP_AVOID),
    _ex("LP03", "M05", "Slow return seated leg press", ["Quadriceps", "Glutes"], "beginner", 2, "10-15", 120,
        "As the seated leg press, with a lighter load and the foot position unchanged.",
        "Take 3 seconds for each return.",
        "Slow return; even pressure.", _LP_AVOID),
    _ex("LP04", "M05", "Single leg press", ["Quadriceps", "Glutes"], "intermediate", 2, "10-12", 120,
        "As the seated leg press, one foot near its normal position and the load reduced "
        "substantially.",
        "Keep the pelvis square and the other leg clear of moving parts.",
        "Keep both hips on the pad.", _LP_AVOID,
        needs_check="Manufacturer permission and coach confirmation of a stable one-leg setup.",
        per_side=True),

    # ---- M06 Biceps curl and triceps press ---------------------------------
    _ex("BC01", "M06", "Machine biceps curl", ["Biceps", "Brachialis"], "beginner", 2, "10-15", 75,
        "Curl mode, the indicated grip, upper arms supported.",
        "Bend the elbows to curl the handles towards the shoulders. Lower without "
        "lifting the upper arms or forcing the elbows straight.",
        "Upper arms still; wrists straight.", _BC_AVOID),
    _ex("TP01", "M06", "Machine triceps press", ["Triceps"], "beginner", 2, "10-15", 75,
        "Triceps mode, the grip shown on the machine, upper arms supported.",
        "Press the handles away by extending the elbows. Return smoothly with the upper "
        "arms on the support.",
        "Move at the elbows; keep the shoulders quiet.", _TP_AVOID),
    _ex("BC02", "M06", "Paused machine biceps curl", ["Biceps", "Brachialis"], "beginner", 2, "10-15", 75,
        "As the machine biceps curl.",
        "Pause 1 second near the top while keeping the upper arms on the support.",
        "Pause without shrugging.", _BC_AVOID),
    _ex("TP02", "M06", "Slow return machine triceps press", ["Triceps"], "beginner", 2, "10-15", 75,
        "As the machine triceps press, with a lighter load.",
        "Take 3 seconds to bend the elbows on the return.",
        "Own the return.", _TP_AVOID),

    # ---- M07 Pectoral fly and rear deltoid ---------------------------------
    _ex("PF01", "M07", "Machine chest fly", ["Pectorals"], "beginner", 2, "12-15", 75,
        "Sit facing away from the pad with the back supported. A small fixed elbow bend; "
        "avoid an excessively wide starting position.",
        "Bring the handles together in front of the chest. Return to a comfortable "
        "stretch with the torso supported.",
        "Hug inward; keep the shoulders comfortable.", _PF_AVOID),
    _ex("RF01", "M07", "Machine rear delt fly", ["Posterior deltoids", "Rhomboids", "Middle trapezius"],
        "beginner", 2, "12-15", 75,
        "Reverse-fly mode, facing into the chest pad, designated handles, soft elbows.",
        "Open the arms out to the sides until roughly level with the torso. Return "
        "smoothly without pulling the chest away from the pad.",
        "Open the arms; keep the neck relaxed.", _RF_AVOID),
    _ex("PF02", "M07", "Paused machine chest fly", ["Pectorals"], "beginner", 2, "12-15", 75,
        "As the machine chest fly.",
        "Hold the closed position for 1 second without banging the handles together.",
        "Squeeze lightly and stay supported.", _PF_AVOID),
    _ex("RF02", "M07", "Paused machine rear delt fly",
        ["Posterior deltoids", "Rhomboids", "Middle trapezius"], "beginner", 2, "12-15", 75,
        "As the machine rear delt fly.",
        "Pause 1 second with the arms comfortably open and the chest against the pad.",
        "Pause without shrugging.", _RF_AVOID),

    # ---- M08 Lat pulldown and seated cable row -----------------------------
    _ex("LD01", "M08", "Overhand lat pulldown", ["Lats", "Biceps"], "beginner", 2, "8-12", 90,
        "The standard bar, grip slightly wider than the shoulders. Thighs secured, "
        "sitting tall with only a small backward lean.",
        "Bring the bar down in front towards the upper chest by driving the elbows down. "
        "Return overhead under control without changing torso angle.",
        "Elbows down; bar stays in front.", _LD_AVOID),
    _ex("LD02", "M08", "Neutral grip lat pulldown", ["Lats", "Biceps"], "intermediate", 2, "8-12", 90,
        "As the overhand lat pulldown, with a neutral-grip attachment, palms facing each "
        "other.",
        "Keep the elbows moving down beside the ribs.",
        "Palms face in; elbows drive down.", _LD_AVOID,
        needs_check="A rated neutral-grip pulldown attachment."),
    _ex("LD03", "M08", "Underhand lat pulldown", ["Lats", "Biceps"], "intermediate", 2, "8-12", 90,
        "As the overhand lat pulldown, with a comfortable shoulder-width underhand grip.",
        "Keep the wrists straight.",
        "Pull down without curling the wrists.", _LD_AVOID,
        needs_check="A bar that permits an unforced underhand grip and a comfortable elbow range."),
    _ex("LD04", "M08", "Single arm lat pulldown", ["Lats", "Biceps"], "intermediate", 2, "10-12", 90,
        "As the overhand lat pulldown, with one D handle on the high pulley and less weight.",
        "Keep both hips level and pull one elbow down beside the ribs.",
        "No sideways lean.", _LD_AVOID,
        needs_check="A rated D handle and a seated setup approved for one-arm work.",
        per_side=True),
    _ex("CR01", "M08", "Close grip seated cable row", ["Lats", "Rhomboids", "Middle trapezius"],
        "beginner", 2, "8-12", 90,
        "The low pulley and a close neutral-grip handle. Feet on the intended supports, "
        "knees soft.",
        "Pull the handle towards the lower ribs with the torso steady. Let the arms reach "
        "forward without rounding the lower back.",
        "Tall torso; elbows beside the ribs.", _CR_AVOID,
        needs_check="The intended row foot supports and a compatible close-grip handle."),
    _ex("CR02", "M08", "Wide grip seated cable row", ["Lats", "Rhomboids", "Middle trapezius"],
        "intermediate", 2, "10-12", 90,
        "As the close grip seated cable row, with a suitable wide bar.",
        "Pull towards the upper abdomen with the elbows moderately out, below shoulder "
        "height.",
        "Wide elbows, relaxed neck.", _CR_AVOID,
        needs_check="An approved wide row attachment and sufficient cable travel."),
    _ex("CR03", "M08", "Single arm seated cable row", ["Lats", "Rhomboids", "Middle trapezius"],
        "intermediate", 2, "10-12", 90,
        "As the close grip seated cable row, with one D handle and less weight.",
        "Pull towards the side of the waist with the hips and shoulders square. Match sides.",
        "Pull one arm; keep your trunk still.", _CR_AVOID,
        needs_check="A rated D handle and a seated-row setup stable for unilateral use.",
        per_side=True),
]


def machine_by_id() -> dict:
    return {m["id"]: m for m in MACHINES}


def exercise_doc(ex: dict) -> dict:
    """One exercise in the shape db.exercises stores, keeping the detail.

    `cues` carries the coaching line the training screen already shows, so the
    richer fields are additive rather than a second way of saying the same
    thing.
    """
    machine = machine_by_id().get(ex["machine_id"], {})
    return {
        "id": f"ex_{ex['id'].lower()}",
        "name": ex["name"],
        "category": "machine",
        "cues": f"{ex['cue']}\n{ex['perform']}",
        "video": None,
        "alternatives": [],
        # The library detail, for the exercise sheet and a coach's induction.
        "machine_id": ex["machine_id"],
        "machine_name": machine.get("name"),
        "load_convention": machine.get("load"),
        "muscles": ex["muscles"],
        "level": ex["level"],
        "default_sets": ex["sets"],
        "default_reps": ex["reps"],
        "rest_sec": ex["rest_sec"],
        "setup": ex["setup"],
        "perform": ex["perform"],
        "avoid": ex["avoid"],
        "per_side": ex["per_side"],
        # Hidden from the member picker until a coach confirms it on the floor.
        "needs_check": ex["needs_check"],
        "verified": not ex["needs_check"],
    }


MACHINE_EXERCISE_DOCS = [exercise_doc(e) for e in MACHINE_EXERCISES]
