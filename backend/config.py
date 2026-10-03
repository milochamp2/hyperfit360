"""Where this server thinks it lives.

Three modules needed the same two URLs and each worked them out for itself,
defaulting to localhost. That default is right on a laptop and quietly wrong in
production: OAuth callbacks and emailed report links would point at 127.0.0.1
on a host nobody can reach, and nothing would fail until a member tried to
connect MyZone.

Resolution order, first hit wins:

  1. PUBLIC_BASE_URL      - set this once a custom domain exists
  2. RENDER_EXTERNAL_URL  - Render sets this itself, so a fresh deploy is
                            correct before anyone configures anything
  3. http://127.0.0.1:8001 - local development
"""
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.config")

LOCAL_API = "http://127.0.0.1:8001"
LOCAL_APP = "http://localhost:8081"

# True when running on Render, which is the signal that a localhost URL is a
# misconfiguration rather than a developer's laptop.
IS_HOSTED = bool(os.environ.get("RENDER") or os.environ.get("RENDER_EXTERNAL_URL"))

def _url(*candidates: str | None) -> str:
    """The first usable URL, with the whitespace a paste leaves behind removed.

    A value pasted into a hosting dashboard often arrives with a trailing
    newline. rstrip("/") does not touch it, so the URL went into an href as
    two lines and every link built from it led nowhere.
    """
    for c in candidates:
        c = (c or "").strip().strip('"\'')
        if c:
            return c.rstrip("/")
    return ""


PUBLIC_BASE_URL = _url(
    os.environ.get("PUBLIC_BASE_URL"),
    os.environ.get("RENDER_EXTERNAL_URL"),
    LOCAL_API,
)

APP_WEB_URL = _url(os.environ.get("APP_WEB_URL"), LOCAL_APP)


def is_local(url: str) -> bool:
    return "localhost" in url or "127.0.0.1" in url


def check() -> list[str]:
    """Problems worth shouting about at startup. Returns human-readable lines."""
    problems = []
    if IS_HOSTED and is_local(PUBLIC_BASE_URL):
        problems.append(
            "PUBLIC_BASE_URL points at localhost on a hosted deploy. OAuth "
            "callbacks and emailed report links will be unreachable. Set it to "
            "the API's public URL.")
    # The app URL pointing at the API is the mistake that sends a member
    # finishing an OAuth connection to a page that does not exist.
    if IS_HOSTED and APP_WEB_URL == PUBLIC_BASE_URL:
        problems.append(
            "APP_WEB_URL is the same as PUBLIC_BASE_URL. It should be where "
            "members open the app, not the API - anyone finishing a MyZone or "
            "Strava connection will be sent to a page that does not exist.")
    if IS_HOSTED and PUBLIC_BASE_URL.startswith("http://"):
        problems.append(
            "PUBLIC_BASE_URL is http, not https. Apple and Google both refuse "
            "insecure OAuth redirects.")
    # An explicitly-set callback overrides everything above, so it can still be
    # a localhost address even when the base URL is right.
    for var in ("MYZONE_REDIRECT_URI",):
        value = os.environ.get(var) or ""
        if IS_HOSTED and value and is_local(value):
            problems.append(
                f"{var} points at localhost. That provider will redirect members "
                "to an address only this server can reach, and the connection "
                "will fail after they approve it.")

    # Sending without the webhook half-works: members' messages reach the
    # coach, and every reply vanishes. Worse than not switching chat on at all.
    wa_send = os.environ.get("WHATSAPP_PHONE_NUMBER_ID") and os.environ.get("WHATSAPP_ACCESS_TOKEN")
    wa_hook = os.environ.get("WHATSAPP_APP_SECRET") and os.environ.get("WHATSAPP_VERIFY_TOKEN")
    if wa_send and not wa_hook:
        problems.append(
            "WhatsApp sending is configured but the webhook is not "
            "(WHATSAPP_APP_SECRET / WHATSAPP_VERIFY_TOKEN). Coaches' replies "
            "will never reach members.")

    if IS_HOSTED and os.environ.get("SEED_ALLOW_WIPE") == "1":
        problems.append(
            "SEED_ALLOW_WIPE=1 is set on a hosted deploy. This wipes every "
            "member account on the next seed version bump. Unset it now.")
    if IS_HOSTED and os.environ.get("EMAIL_DEV_ECHO", "").lower() in ("1", "true", "yes"):
        problems.append(
            "EMAIL_DEV_ECHO is on, so emails are logged instead of sent. "
            "Members will never receive password resets.")
    return problems


def log_startup():
    logger.info("public base URL: %s", PUBLIC_BASE_URL)
    logger.info("app web URL:     %s", APP_WEB_URL)
    for problem in check():
        logger.error("CONFIG: %s", problem)
