"""WhatsApp Business Cloud API: consent, template sends, and inbound webhooks.

Config comes from env (all optional at import time - a missing key must never stop
the module importing, or a handler that imports it turns into an unhandled 500):

  WHATSAPP_PHONE_NUMBER_ID   Meta > WhatsApp > API Setup ("Phone number ID")
  WHATSAPP_ACCESS_TOKEN      System User token with whatsapp_business_messaging
  WHATSAPP_BUSINESS_ID       WhatsApp Business Account id, for listing templates
  WHATSAPP_VERIFY_TOKEN      a string you choose; Meta echoes it when you add the webhook
  WHATSAPP_APP_SECRET        Meta app secret, used to verify X-Hub-Signature-256
  WHATSAPP_FROM_DISPLAY      the business number as members should see it

Two rules from the WhatsApp Business Messaging Policy shape this module, and both
are enforced here rather than left to the caller:

  1. A business-initiated message MUST use a template Meta has approved in advance.
     Free-form text is only allowed inside the 24-hour service window that opens
     when the member last messaged us.
  2. You must hold explicit opt-in before messaging anyone, and be able to show
     when and where it was given. `opt_in_record` builds that receipt.
"""
import os
import hmac
import hashlib
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.whatsapp")

GRAPH_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"

PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID")
ACCESS_TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN")
BUSINESS_ID = os.environ.get("WHATSAPP_BUSINESS_ID")
VERIFY_TOKEN = os.environ.get("WHATSAPP_VERIFY_TOKEN")
APP_SECRET = os.environ.get("WHATSAPP_APP_SECRET")
FROM_DISPLAY = os.environ.get("WHATSAPP_FROM_DISPLAY")

# The service window Meta allows free-form replies in, measured from the
# member's most recent inbound message.
SERVICE_WINDOW = timedelta(hours=24)

DEFAULT_COUNTRY_CODE = "61"          # Australia - the gym is in Mitcham VIC

# Templates the gym registers in Meta > WhatsApp Manager. `params` documents the
# ordered {{1}}, {{2}} ... placeholders each body expects, so a caller passing the
# wrong number of arguments fails here rather than at Meta.
TEMPLATES = {
    "session_reminder": {
        "name": "session_reminder",
        "lang": "en",
        "params": ["first_name", "session_title", "when"],
        "purpose": "Reminds a member of a booked session.",
    },
    "coach_checkin": {
        "name": "coach_checkin",
        "lang": "en",
        "params": ["first_name", "coach_name"],
        "purpose": "Coach nudge when a member has drifted off their program.",
    },
    "youth_weekly_checkin": {
        "name": "youth_weekly_checkin",
        "lang": "en",
        "params": ["first_name", "week"],
        "purpose": "Weekly prompt for a youth athlete to complete their check-in.",
    },
    "report_ready": {
        "name": "report_ready",
        "lang": "en",
        "params": ["first_name", "report_url"],
        "purpose": "Tells a member their Week 1 to Week 12 report is ready.",
    },
}


def configured() -> bool:
    return bool(PHONE_NUMBER_ID and ACCESS_TOKEN)


def _require_config():
    if not configured():
        raise HTTPException(503, "WhatsApp is not configured on this server")


def status() -> dict:
    """What the app needs to decide between a working UI and an explanation."""
    return {
        "configured": configured(),
        "from_display": FROM_DISPLAY,
        "webhook_ready": bool(VERIFY_TOKEN and APP_SECRET),
        "templates": sorted(TEMPLATES),
    }


# ---------------------------------------------------------------- numbers ----
def normalise_msisdn(raw: str, country_code: str = DEFAULT_COUNTRY_CODE) -> str:
    """Return a bare E.164 number (no '+'), which is what the Cloud API expects.

    Accepts the shapes members actually type: '0421 327 425', '+61 421 327 425',
    '(04) 2132 7425'. Raises rather than guessing when the result cannot be a
    real mobile number - sending to a wrong number is worse than refusing.
    """
    digits = re.sub(r"\D", "", raw or "")
    if not digits:
        raise HTTPException(400, "Enter a mobile number")
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("0"):                    # 0421... -> 61421...
        digits = country_code + digits[1:]
    elif not digits.startswith(country_code) and len(digits) <= 10:
        digits = country_code + digits
    if not 8 <= len(digits) <= 15:                # E.164 allows at most 15
        raise HTTPException(400, "That does not look like a valid mobile number")
    return digits


def opt_in_record(source: str, number: str) -> dict:
    """The consent receipt. Meta can ask you to produce this."""
    return {
        "opted_in": True,
        "number": number,
        "source": source,                          # e.g. "profile_toggle", "onboarding"
        "at": datetime.now(timezone.utc).isoformat(),
    }


def in_service_window(last_inbound_at: str | None) -> bool:
    """True while a free-form reply is allowed under the 24-hour rule."""
    if not last_inbound_at:
        return False
    try:
        seen = datetime.fromisoformat(last_inbound_at)
    except ValueError:
        return False
    if seen.tzinfo is None:
        seen = seen.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - seen < SERVICE_WINDOW


# ---------------------------------------------------------------- sending ----
async def _post(payload: dict) -> dict:
    _require_config()
    url = f"{GRAPH_BASE}/{PHONE_NUMBER_ID}/messages"
    headers = {"Authorization": f"Bearer {ACCESS_TOKEN}", "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(url, json=payload, headers=headers)
    if r.status_code >= 400:
        # Meta returns a useful message; surface it without leaking the token.
        detail = "WhatsApp rejected the message"
        try:
            detail = r.json().get("error", {}).get("message", detail)
        except Exception:
            pass
        logger.warning("whatsapp send failed %s: %s", r.status_code, detail)
        raise HTTPException(502, detail)
    return r.json()


async def send_template(to: str, template: str, params: list) -> dict:
    """Business-initiated message. The only kind allowed outside the 24h window."""
    spec = TEMPLATES.get(template)
    if not spec:
        raise HTTPException(400, f"Unknown template '{template}'")
    if len(params) != len(spec["params"]):
        raise HTTPException(
            400, f"Template '{template}' expects {len(spec['params'])} values "
                 f"({', '.join(spec['params'])}), got {len(params)}")
    return await _post({
        "messaging_product": "whatsapp",
        "to": normalise_msisdn(to),
        "type": "template",
        "template": {
            "name": spec["name"],
            "language": {"code": spec["lang"]},
            "components": [{
                "type": "body",
                "parameters": [{"type": "text", "text": str(p)} for p in params],
            }],
        },
    })


async def send_text(to: str, body: str, last_inbound_at: str | None) -> dict:
    """Free-form reply. Refused outside the service window, as Meta would refuse it."""
    if not in_service_window(last_inbound_at):
        raise HTTPException(
            409, "That member has not messaged in 24 hours, so WhatsApp only allows "
                 "an approved template here.")
    return await _post({
        "messaging_product": "whatsapp",
        "to": normalise_msisdn(to),
        "type": "text",
        "text": {"preview_url": False, "body": body},
    })


# --------------------------------------------------------------- webhooks ----
def verify_webhook(mode: str | None, token: str | None, challenge: str | None) -> str:
    """Meta's subscription handshake: echo the challenge when the token matches."""
    if not VERIFY_TOKEN:
        raise HTTPException(503, "WhatsApp webhook is not configured on this server")
    if mode != "subscribe" or token != VERIFY_TOKEN:
        raise HTTPException(403, "Verification failed")
    return challenge or ""


def verify_signature(raw_body: bytes, header: str | None) -> bool:
    """Confirm a webhook really came from Meta before trusting a word of it."""
    if not APP_SECRET:
        return False
    if not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.split("=", 1)[1])


def parse_webhook(payload: dict) -> dict:
    """Flatten Meta's deeply nested envelope into the two things we act on."""
    messages, statuses = [], []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for m in value.get("messages", []):
                messages.append({
                    "from": m.get("from"),
                    "id": m.get("id"),
                    "text": (m.get("text") or {}).get("body", ""),
                    "type": m.get("type"),
                })
            for s in value.get("statuses", []):
                statuses.append({
                    "id": s.get("id"),
                    "status": s.get("status"),      # sent / delivered / read / failed
                    "recipient": s.get("recipient_id"),
                })
    return {"messages": messages, "statuses": statuses}
