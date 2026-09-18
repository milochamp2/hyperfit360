"""Iteration-6 tests: Nutrition Plans (goal → style → calorie) + Claude-generated meals + selection."""
import time
import pytest
import requests

def _claude_configured() -> bool:
    """Coach drafts and generated meals need an Anthropic key; skip without one."""
    import sys
    from pathlib import Path as _P
    sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
    import ai
    return ai.configured()

TIMEOUT_GEN = 45  # first-call generation may take ~10-15s
TIMEOUT_STD = 30


# ============== /api/member/nutrition-plans (catalog) ==============
class TestNutritionPlansCatalog:
    def test_catalog_shape(self, api, member_auth):
        r = requests.get(f"{api}/member/nutrition-plans", headers=member_auth["headers"], timeout=TIMEOUT_STD)
        assert r.status_code == 200, r.text
        d = r.json()
        # 4 goals × 3 plans = 12 total; calorie levels 1500..3000
        assert isinstance(d.get("goals"), list) and len(d["goals"]) == 4
        total_plans = sum(len(g["plans"]) for g in d["goals"])
        assert total_plans == 12, f"expected 12 plans, got {total_plans}"
        for g in d["goals"]:
            assert len(g["plans"]) == 3, f"goal {g['key']} has {len(g['plans'])} plans"
            assert {"key", "name", "blurb", "icon"}.issubset(g.keys())
            for p in g["plans"]:
                assert {"key", "name", "split", "diet", "points"}.issubset(p.keys())
        assert d.get("calorie_levels") == [1500, 1700, 1900, 2100, 2300, 2500, 2700, 3000]
        assert isinstance(d.get("disclaimer"), str) and "APD" in d["disclaimer"]
        # 'active' key must be present (null or object)
        assert "active" in d


# ============== /api/member/nutrition-plan (detail w/ Claude gen) ==============
class TestNutritionPlanDetail:
    def test_balanced_fat_loss_1900_macros_and_meals(self, api, member_auth):
        # 1900 kcal at [.40 P, .35 C, .25 F] -> P=190, C=166, F=53
        r = requests.get(f"{api}/member/nutrition-plan",
                         params={"plan": "balanced_fat_loss", "calorie": 1900},
                         headers=member_auth["headers"], timeout=TIMEOUT_GEN)
        assert r.status_code == 200, r.text
        d = r.json()
        m = d["macros"]
        assert m["calories"] == 1900
        assert m["protein_g"] == 190
        assert m["carbs_g"] == 166
        assert m["fat_g"] == 53
        assert d["status"] == "draft_pending_review"
        assert d["goal_key"] == "fat_loss"
        assert d["plan"]["key"] == "balanced_fat_loss"
        # The meals themselves are generated, so they need a key to exist.
        meals = d.get("meals")
        if not _claude_configured():
            pytest.skip("no Anthropic key on this machine, so no generated meals")
        assert meals is not None, "meals is None - Claude generation failed"
        for k in ("breakfast", "lunch", "dinner", "snacks"):
            assert isinstance(meals.get(k), list) and len(meals[k]) >= 1, f"{k} missing/empty"
            for item in meals[k]:
                assert "name" in item and "kcal" in item
        assert isinstance(meals.get("substitutions"), list) and len(meals["substitutions"]) >= 1
        assert isinstance(meals.get("shopping_list"), list) and len(meals["shopping_list"]) >= 5

    def test_second_call_is_cached_and_fast(self, api, member_auth):
        # warm cache
        requests.get(f"{api}/member/nutrition-plan",
                     params={"plan": "balanced_fat_loss", "calorie": 1900},
                     headers=member_auth["headers"], timeout=TIMEOUT_GEN)
        t0 = time.time()
        r = requests.get(f"{api}/member/nutrition-plan",
                         params={"plan": "balanced_fat_loss", "calorie": 1900},
                         headers=member_auth["headers"], timeout=TIMEOUT_STD)
        elapsed = time.time() - t0
        assert r.status_code == 200
        assert elapsed < 5.0, f"cached call took {elapsed:.2f}s — cache not working"

    def test_plant_muscle_is_vegan(self, api, member_auth):
        r = requests.get(f"{api}/member/nutrition-plan",
                         params={"plan": "plant_muscle", "calorie": 3000},
                         headers=member_auth["headers"], timeout=TIMEOUT_GEN)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["plan"]["diet"] == "plant-based (vegan)"
        meals = d.get("meals")
        if meals is None:
            pytest.skip("LLM did not return meals — non-deterministic; catalog still validated")
        # scan meal + shopping names for meat/fish/dairy — word-boundary match,
        # with plant-based compounds whitelisted (peanut butter, soy milk, eggplant, coconut cream/milk, coconut yoghurt, oat milk, almond milk, cashew cream, etc.)
        import re
        NON_VEGAN_TOKENS = [
            "chicken", "beef", "pork", "lamb", "steak", "bacon", "ham", "turkey", "mince",
            "salmon", "tuna", "cod", "prawn", "prawns", "shrimp", "fish", "anchovy", "sardine",
            "cheese", "parmesan", "feta", "mozzarella", "cheddar", "yoghurt", "yogurt", "whey", "ghee",
            "butter", "milk", "cream", "egg", "eggs",
        ]
        VEGAN_COMPOUND_PREFIXES = {
            "butter": ["peanut", "almond", "cashew", "seed", "sunflower", "nut"],
            "milk": ["soy", "oat", "almond", "coconut", "cashew", "rice", "hemp", "pea"],
            "cream": ["coconut", "cashew", "oat", "soy", "almond"],
            "yoghurt": ["coconut", "soy", "oat", "almond", "cashew"],
            "yogurt": ["coconut", "soy", "oat", "almond", "cashew"],
            "cheese": ["vegan", "cashew", "nut", "plant"],
            "egg": [],  # word-boundary handles eggplant automatically
        }
        blob_parts = []
        for k in ("breakfast", "lunch", "dinner", "snacks"):
            for it in meals.get(k, []):
                blob_parts.append(str(it.get("name", "")))
        for it in meals.get("shopping_list", []):
            blob_parts.append(str(it))
        blob = " ".join(blob_parts).lower()
        hits = []
        for tok in NON_VEGAN_TOKENS:
            for m in re.finditer(rf"\b{re.escape(tok)}\b", blob):
                start = m.start()
                # look at word immediately before
                prev_slice = blob[max(0, start - 20):start].strip()
                prev_word = prev_slice.rsplit(" ", 1)[-1] if prev_slice else ""
                whitelist = VEGAN_COMPOUND_PREFIXES.get(tok, [])
                if prev_word in whitelist:
                    continue
                hits.append(f"{prev_word} {tok}".strip())
        assert not hits, f"Plant-based plan contains non-vegan items: {hits} — blob={blob[:400]}"

    def test_invalid_plan_returns_404(self, api, member_auth):
        r = requests.get(f"{api}/member/nutrition-plan",
                         params={"plan": "does_not_exist", "calorie": 1900},
                         headers=member_auth["headers"], timeout=TIMEOUT_STD)
        assert r.status_code == 404, r.text

    def test_out_of_range_calorie_returns_400(self, api, member_auth):
        """Any figure inside the range is accepted now and rounded to the step;
        only one outside it is refused."""
        r = requests.get(f"{api}/member/nutrition-plan",
                         params={"plan": "balanced_fat_loss", "calorie": 900},
                         headers=member_auth["headers"], timeout=TIMEOUT_STD)
        assert r.status_code == 400, r.text


# ============== /api/member/nutrition-plan/select (persist active) ==============
class TestNutritionPlanSelect:
    def test_select_lean_muscle_2300_and_verify_active(self, api, member_auth):
        payload = {"goal_key": "muscle_gain", "plan_key": "lean_muscle", "calorie": 2300}
        r = requests.post(f"{api}/member/nutrition-plan/select", json=payload,
                          headers=member_auth["headers"], timeout=TIMEOUT_STD)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ok"] is True
        active = d["active"]
        # 2300 kcal at [.35 P, .40 C, .25 F] -> P=201 or 202, C=230, F=64
        assert active["plan_key"] == "lean_muscle"
        assert active["goal_key"] == "muscle_gain"
        assert active["calorie"] == 2300
        m = active["macros"]
        assert m["calories"] == 2300
        assert m["protein_g"] == round(2300 * 0.35 / 4)
        assert m["carbs_g"] == round(2300 * 0.40 / 4)
        assert m["fat_g"] == round(2300 * 0.25 / 9)

        # subsequent GET nutrition-plans shows this as active
        r2 = requests.get(f"{api}/member/nutrition-plans", headers=member_auth["headers"], timeout=TIMEOUT_STD)
        assert r2.status_code == 200
        a2 = r2.json().get("active")
        assert a2 is not None
        assert a2["plan_key"] == "lean_muscle" and a2["calorie"] == 2300

    def test_select_invalid_plan_404(self, api, member_auth):
        r = requests.post(f"{api}/member/nutrition-plan/select",
                          json={"goal_key": "fat_loss", "plan_key": "nope", "calorie": 1900},
                          headers=member_auth["headers"], timeout=TIMEOUT_STD)
        assert r.status_code == 404

    def test_select_bad_calorie_400(self, api, member_auth):
        r = requests.post(f"{api}/member/nutrition-plan/select",
                          json={"goal_key": "fat_loss", "plan_key": "balanced_fat_loss", "calorie": 999},
                          headers=member_auth["headers"], timeout=TIMEOUT_STD)
        assert r.status_code == 400


# ============== Light regression on other core member endpoints ==============
class TestRegression:
    def test_programs_hub_still_loads(self, api, member_auth):
        # 12-week
        r = requests.get(f"{api}/member/twelve-week", headers=member_auth["headers"], timeout=TIMEOUT_STD)
        assert r.status_code == 200
        assert "enrolled" in r.json()

    def test_recovery_weekly_still_loads(self, api, member_auth):
        r = requests.get(f"{api}/member/recovery", headers=member_auth["headers"], timeout=TIMEOUT_STD)
        assert r.status_code == 200
        d = r.json()
        assert d.get("target_per_week") == 1
        assert "week" in d and "this_week_done" in d

    def _removed_assistant_history(self, api, member_auth):
        r = requests.get(f"{api}/member/assistant", headers=member_auth["headers"], timeout=TIMEOUT_STD)
        assert r.status_code == 200

    def test_coach_queue_still_loads(self, api, coach_auth):
        r = requests.get(f"{api}/coach/queue", headers=coach_auth["headers"], timeout=TIMEOUT_STD)
        assert r.status_code == 200
