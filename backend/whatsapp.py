"""Coach chat relay over the WhatsApp Business Cloud API.

Members type in the app; the message is delivered to the coach's own WhatsApp
from the gym's business number. The coach swipes right on it and replies in
WhatsApp as normal, and the reply comes back to that member's chat in the app.
Coaches never have to open HYPERFIT360 to answer.

Config (all optional at import time - a missing key must never stop the module
importing, or every handler that imports it turns into an unhandled 500):

  WHATSAPP_PHONE_NUMBER_ID   Meta > WhatsApp > API Setup ("Phone number ID") of
                             the business number messages are sent FROM
  WHATSAPP_ACCESS_TOKEN      System User token with whatsapp_business_messaging
  WHATSAPP_APP_SECRET        Meta app secret, used to verify X-Hub-Signature-256
  WHATSAPP_VERIFY_TOKEN      a string you choose; Meta echoes it when you add the webhook
  WHATSAPP_COACH_NUMBER      the coach phone messages are delivered TO (E.164,
                             digits only). Defaults to the gym's WhatsApp line.
  WHATSAPP_RELAY_TEMPLATE    approved template used outside the 24-hour window
                             (default "member_message", body: {{1}} name, {{2}} text)
  WHATSAPP_TEMPLATE_LANG     that template's language code (default "en")
  WHATSAPP_GRAPH_BASE        tests only: points sends at a local fake of Meta's API

The WhatsApp Business Messaging Policy shapes one thing here. The business
number may only send free-form text to the coach within 24 hours of the coach
last messaging it (the "service window"). Outside it, only a template Meta has
approved in advance is allowed. Coaches reply often, so most relays go out as
free text; the template covers the first message of a quiet day.
"""
import hashlib
import hmac
import logging
import os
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

SERVICE_WINDOW = timedelta(hours=24)
DEFAULT_COUNTRY_CODE = "61"          # Australia - the gym is in Mitcham VIC

# Meta's code for "outside the service window, send a template instead". The
# window is tracked locally too, but Meta's clock is the one that counts.
ERR_REENGAGEMENT = 131047

# What the coach sees when a reply cannot be matched to a member.
HOW_TO_REPLY = ("To answer a member, swipe right on their message and reply to it. "
                "That's how HYPERFIT360 knows who the reply is for.")
TEXT_ONLY = "Only text replies reach the app for now. Please type your reply."


def which_member(waiting_first_names: list[str]) -> str:
    """The tip for a reply that is not linked to a member's message.

    With nobody waiting it is the plain how-to; with several, it names who is
    waiting so the coach knows which message to swipe on.
    """
    names = [n for n in waiting_first_names if n][:5]
    if not names:
        return HOW_TO_REPLY
    who = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return (f"{who} {'is' if len(names) == 1 else 'are'} waiting for a reply. "
            "Swipe right on the message you're answering so it reaches the right person.")


def sent_to(first_name: str) -> str:
    """Confirmation after a plain reply went to the only member waiting."""
    return f"✓ Sent to {first_name or 'the member'} in the HYPERFIT360 app."


def _env(name: str, default: str | None = None) -> str | None:
    return (os.environ.get(name) or default or None)


# Read per call rather than at import, so tests and a redeploy with new keys
# never see a stale value.
def phone_number_id() -> str | None:
    return _env("WHATSAPP_PHONE_NUMBER_ID")


def access_token() -> str | None:
    return _env("WHATSAPP_ACCESS_TOKEN")


def app_secret() -> str | None:
    return _env("WHATSAPP_APP_SECRET")


def verify_token() -> str | None:
    return _env("WHATSAPP_VERIFY_TOKEN")


def template_name() -> str:
    return _env("WHATSAPP_RELAY_TEMPLATE", "member_message")


def template_lang() -> str:
    return _env("WHATSAPP_TEMPLATE_LANG", "en")


def coach_number(fallback: str | None = None) -> str | None:
    raw = _env("WHATSAPP_COACH_NUMBER", fallback)
    try:
        return normalise_msisdn(raw) if raw else None
    except HTTPException:
        logger.error("WHATSAPP_COACH_NUMBER is not a valid number")
        return None


def configured() -> bool:
    """Sending works. Replies also need the webhook, see webhook_ready()."""
    return bool(phone_number_id() and access_token())


def webhook_ready() -> bool:
    return bool(app_secret() and verify_token())


# ---------------------------------------------------------------- numbers ----
def normalise_msisdn(raw: str, country_code: str = DEFAULT_COUNTRY_CODE) -> str:
    """Return a bare E.164 number (no '+'), which is what the Cloud API expects.

    Accepts '0409 732 117', '+61 409 732 117', '61409732117'. Raises rather than
    guessing when the result cannot be a real number - delivering a member's
    message to a stranger is worse than refusing.
    """
    digits = re.sub(r"\D", "", raw or "")
    if not digits:
        raise HTTPException(400, "Enter a mobile number")
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("0"):                    # 0409... -> 61409...
        digits = country_code + digits[1:]
    elif not digits.startswith(country_code) and len(digits) <= 10:
        digits = country_code + digits
    if not 8 <= len(digits) <= 15:                # E.164 allows at most 15
        raise HTTPException(400, "That does not look like a valid mobile number")
    return digits


def in_service_window(last_inbound_at: str | None, now: datetime | None = None) -> bool:
    """True while free-form text to this number is allowed under the 24-hour rule."""
    if not last_inbound_at:
        return False
    try:
        seen = datetime.fromisoformat(last_inbound_at)
    except ValueError:
        return False
    if seen.tzinfo is None:
        seen = seen.replace(tzinfo=timezone.utc)
    return (now or datetime.now(timezone.utc)) - seen < SERVICE_WINDOW


# --------------------------------------------------------------- messages ----
def relay_text(member_name: str, text: str) -> str:
    """The free-form version the coach sees inside the service window.

    Every member's message arrives from the same business number, so the
    member's name is the first thing on the screen - and in the notification
    preview - or the coach cannot tell two members apart.
    """
    name = (member_name or "").strip() or "A member"
    first = name.split(" ")[0]
    return (f"👤 *{name}* · HYPERFIT360 app\n\n{text}\n\n"
            f"_Swipe right on this message to reply to {first}._")


def template_param(text: str, limit: int = 900) -> str:
    """Meta refuses template values containing newlines, tabs or 4+ spaces in a row."""
    flat = re.sub(r"\s+", " ", text or "").strip()
    return flat[:limit]


class SendError(Exception):
    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code


async def _post(payload: dict) -> str:
    """Send one message and return its WhatsApp message id (wamid)."""
    if not configured():
        raise SendError("WhatsApp is not configured on this server")
    base = (os.environ.get("WHATSAPP_GRAPH_BASE") or GRAPH_BASE).rstrip("/")
    url = f"{base}/{phone_number_id()}/messages"
    headers = {"Authorization": f"Bearer {access_token()}", "Content-Type": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(url, json=payload, headers=headers)
    except httpx.HTTPError as e:
        logger.warning("whatsapp unreachable: %s", e)
        raise SendError("WhatsApp could not be reached")
    if r.status_code >= 400:
        # Meta's message is useful; surface it without ever logging the token.
        code, detail = None, "WhatsApp rejected the message"
        try:
            err = r.json().get("error", {})
            code, detail = err.get("code"), err.get("message") or detail
        except Exception:
            pass
        logger.warning("whatsapp send failed %s (%s): %s", r.status_code, code, detail)
        raise SendError(detail, code)
    try:
        return r.json()["messages"][0]["id"]
    except (KeyError, IndexError, ValueError):
        raise SendError("WhatsApp accepted the message but returned no id")


async def send_text(to: str, body: str) -> str:
    return await _post({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"preview_url": False, "body": body[:4096]},
    })


async def send_template(to: str, params: list[str]) -> str:
    return await _post({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "template",
        "template": {
            "name": template_name(),
            "language": {"code": template_lang()},
            "components": [{
                "type": "body",
                "parameters": [{"type": "text", "text": template_param(p)} for p in params],
            }],
        },
    })


async def relay_to_coach(to: str, member_name: str, text: str, window_open: bool) -> tuple[str, str]:
    """Deliver a member's message. Returns (wamid, "text" | "template").

    Free text inside the window, the approved template outside it. If our
    record of the window is stale, Meta says so and the template goes instead.
    """
    if window_open:
        try:
            return await send_text(to, relay_text(member_name, text)), "text"
        except SendError as e:
            if e.code != ERR_REENGAGEMENT:
                raise
    return await send_template(to, [member_name, text]), "template"


# --------------------------------------------------------------- webhooks ----
def verify_webhook(mode: str | None, token: str | None, challenge: str | None) -> str:
    """Meta's subscription handshake: echo the challenge when the token matches."""
    expected = verify_token()
    if not expected:
        raise HTTPException(503, "WhatsApp webhook is not configured on this server")
    if mode != "subscribe" or not token or not hmac.compare_digest(token, expected):
        raise HTTPException(403, "Verification failed")
    return challenge or ""


def verify_signature(raw_body: bytes, header: str | None) -> bool:
    """Confirm a webhook really came from Meta before trusting a word of it."""
    secret = app_secret()
    if not secret or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.split("=", 1)[1])


def parse_webhook(payload: dict) -> dict:
    """Flatten Meta's deeply nested envelope into the two things we act on."""
    messages, statuses = [], []
    for entry in (payload or {}).get("entry", []) or []:
        for change in entry.get("changes", []) or []:
            value = change.get("value", {}) or {}
            wa_ids = [c.get("wa_id") for c in value.get("contacts", []) or [] if isinstance(c, dict)]
            for i, m in enumerate(value.get("messages", []) or []):
                messages.append({
                    "from": m.get("from"),
                    # The sender's number as a contact. Kept because with WhatsApp
                    # usernames `from` can carry a user id instead of the number.
                    "wa_id": wa_ids[i] if i < len(wa_ids) else (wa_ids[0] if wa_ids else None),
                    "id": m.get("id"),
                    "type": m.get("type"),
                    "text": (m.get("text") or {}).get("body", ""),
                    # Present when the coach swiped right on a message to reply.
                    "context_id": (m.get("context") or {}).get("id"),
                })
            for s in value.get("statuses", []) or []:
                statuses.append({
                    "id": s.get("id"),
                    "status": s.get("status"),      # sent / delivered / read / failed
                })
    return {"messages": messages, "statuses": statuses}


def sender_of(msg: dict) -> str | None:
    """The phone number an inbound message came from, digits only.

    `from` is normally the number. A user id (BSUID, e.g. "US.1349...") is not
    one, and reading digits out of it would invent a number, so only values
    that are plainly a phone number count.
    """
    for value in (msg.get("from"), msg.get("wa_id")):
        if isinstance(value, str) and re.fullmatch(r"\+?\d{6,15}", value.strip()):
            return value.strip().lstrip("+")
    return None


def masked(number: str | None) -> str:
    """Enough of a number to tell two apart in a diagnostic, not enough to dial."""
    return f"...{number[-3:]}" if number else "(none)"


async def _graph(method: str, path: str) -> tuple[int, dict]:
    """One admin Graph call, answered as (HTTP status, body). Never logs the token."""
    if not access_token():
        return 0, {"error": "WHATSAPP_ACCESS_TOKEN is not set"}
    base = (os.environ.get("WHATSAPP_GRAPH_BASE") or GRAPH_BASE).rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.request(method, f"{base}/{path}",
                                     headers={"Authorization": f"Bearer {access_token()}"})
    except httpx.HTTPError as e:
        return 0, {"error": f"WhatsApp could not be reached: {e}"}
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, {"raw": r.text[:300]}


# Meta only sends a WhatsApp account's inbound messages to apps subscribed to
# that account. The dashboard's webhook test bypasses this, so a passing test
# proves the URL and secret, not that coach replies will arrive.
async def subscribed_apps(waba_id: str) -> tuple[int, dict]:
    return await _graph("GET", f"{waba_id}/subscribed_apps")


async def subscribe_app(waba_id: str) -> tuple[int, dict]:
    return await _graph("POST", f"{waba_id}/subscribed_apps")
