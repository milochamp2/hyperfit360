"""Production configuration, and the mistakes that only show up in production.

Every setting here is one that looks correct on a laptop and is quietly wrong
once deployed. A localhost callback does not fail at boot - it fails weeks
later when a member taps Connect MyZone and gets redirected to an address only
the server itself can reach.

These run the resolution logic in a controlled environment rather than against
a live server, so they test the decision rather than today's .env file.
"""
import importlib
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture
def env(monkeypatch):
    """Reload config under a chosen environment.

    config.py resolves at import time, and .env is loaded into os.environ, so a
    realistic test has to clear the local values before reloading rather than
    just setting the ones it cares about.
    """
    def _load(**overrides):
        for key in ("PUBLIC_BASE_URL", "APP_WEB_URL", "RENDER", "RENDER_EXTERNAL_URL",
                    "MYZONE_REDIRECT_URI", "STRAVA_REDIRECT_URI",
                    "SEED_ALLOW_WIPE", "EMAIL_DEV_ECHO"):
            monkeypatch.delenv(key, raising=False)
        for key, value in overrides.items():
            monkeypatch.setenv(key, value)

        import config
        # load_dotenv does not override what is already set, and we just cleared
        # these, so a reload would read .env back in. Block that for the test.
        monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
        return importlib.reload(config)
    yield _load

    # Leave the module as the rest of the suite expects to find it.
    monkeypatch.undo()
    import config
    importlib.reload(config)


class TestUrlResolution:
    def test_an_explicit_setting_wins(self, env):
        c = env(PUBLIC_BASE_URL="https://api.hyperfit.com.au",
                RENDER_EXTERNAL_URL="https://ignored.onrender.com")
        assert c.PUBLIC_BASE_URL == "https://api.hyperfit.com.au"

    def test_render_supplies_a_working_url_when_nobody_sets_one(self, env):
        """A fresh deploy is correct before anyone configures anything."""
        c = env(RENDER="true", RENDER_EXTERNAL_URL="https://hyperfit360-api.onrender.com")
        assert c.PUBLIC_BASE_URL == "https://hyperfit360-api.onrender.com"

    def test_local_development_still_falls_back_to_localhost(self, env):
        c = env()
        assert c.PUBLIC_BASE_URL == "http://127.0.0.1:8001"
        assert not c.IS_HOSTED

    def test_a_trailing_slash_is_stripped(self, env):
        """Otherwise every built URL contains a double slash."""
        c = env(PUBLIC_BASE_URL="https://api.hyperfit.com.au/")
        assert c.PUBLIC_BASE_URL == "https://api.hyperfit.com.au"


class TestLocalIsFine:
    def test_localhost_is_not_a_problem_on_a_laptop(self, env):
        c = env()
        assert c.check() == [], "local development must not be nagged at"


class TestHostedProblems:
    def test_localhost_base_url_is_reported(self, env):
        c = env(RENDER="true", PUBLIC_BASE_URL="http://localhost:8001")
        assert any("PUBLIC_BASE_URL points at localhost" in p for p in c.check())

    def test_plain_http_is_reported(self, env):
        """Apple and Google both refuse insecure OAuth redirects."""
        c = env(RENDER="true", PUBLIC_BASE_URL="http://api.hyperfit.com.au")
        assert any("http, not https" in p for p in c.check())

    def test_a_localhost_callback_is_reported(self, env):
        """An explicit callback overrides the base URL, so it needs its own check."""
        c = env(RENDER="true", PUBLIC_BASE_URL="https://api.hyperfit.com.au",
                MYZONE_REDIRECT_URI="http://127.0.0.1:8001/api/member/myzone/callback")
        assert any("MYZONE_REDIRECT_URI" in p for p in c.check())

    def test_the_seed_wipe_flag_is_reported(self, env):
        """This one deletes every member account. It must never be set in production."""
        c = env(RENDER="true", PUBLIC_BASE_URL="https://api.hyperfit.com.au",
                SEED_ALLOW_WIPE="1")
        assert any("SEED_ALLOW_WIPE" in p for p in c.check())

    def test_swallowed_email_is_reported(self, env):
        """Silently logging emails means nobody can reset a password."""
        c = env(RENDER="true", PUBLIC_BASE_URL="https://api.hyperfit.com.au",
                EMAIL_DEV_ECHO="1")
        assert any("EMAIL_DEV_ECHO" in p for p in c.check())

    def test_a_correct_production_setup_reports_nothing(self, env):
        c = env(RENDER="true", PUBLIC_BASE_URL="https://api.hyperfit.com.au",
                APP_WEB_URL="https://app.hyperfit.com.au",
                MYZONE_REDIRECT_URI="https://api.hyperfit.com.au/api/member/myzone/callback")
        assert c.check() == []


class TestSecretsFailFast:
    """These have no safe default, so the service must refuse to start without
    them rather than come up in a broken or insecure state."""

    @pytest.mark.parametrize("var", ["MONGO_URL", "DB_NAME", "JWT_SECRET"])
    def test_required_secrets_are_read_without_a_fallback(self, var):
        import re
        for name in ("db.py", "security.py"):
            source = (Path(__file__).resolve().parents[1] / name).read_text(encoding="utf-8")
            if var in source:
                assert re.search(rf'os\.environ\["{var}"\]', source), (
                    f"{var} must be os.environ[...] so a missing value stops the "
                    f"deploy, not os.environ.get with a default"
                )
                return
        pytest.fail(f"{var} is not read anywhere it was expected")
