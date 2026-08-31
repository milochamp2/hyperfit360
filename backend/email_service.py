"""Emergent-managed transactional email (Resend proxy). See RESEND_EMAIL_PLAYBOOK."""
import os
import re
import ipaddress
import logging
import httpx
from html.parser import HTMLParser
from urllib.parse import urlparse

from fastapi import HTTPException
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.email")

# Emergent managed email proxy. CONSTANT — never read from env (survives deploy).
EMAIL_BASE_URL = "https://integrations.emergentagent.com"
# Read lazily, not with os.environ[...]: importing this module must never raise, or
# callers that import it inside a request handler turn a missing key into an
# unhandled 500 (which also strips CORS headers, so the browser just sees
# "Failed to fetch" instead of a real message).
EMAIL_KEY = os.environ.get("EMERGENT_EMAIL_KEY")
EMAIL_FROM_NAME = os.environ.get("EMAIL_FROM_NAME", "HYPERFIT360")  # this app's OWN brand (G1)
EMAIL_REPLY_TO = os.environ.get("EMAIL_REPLY_TO")

# Local dev with no email provider: log the message instead of sending it, so flows
# like password reset can be finished offline. Leave this OFF in production — it puts
# reset codes in your server log.
EMAIL_DEV_ECHO = os.environ.get("EMAIL_DEV_ECHO", "").strip().lower() in ("1", "true", "yes")

_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "is.gd", "cutt.ly", "goo.gl", "rebrand.ly")
_CRED_ASK = ("reply with your password", "reply with the code", "send your password", "cvv",
             "send us your password", "enter your password below", "confirm your card number",
             "your full card number", "seed phrase", "recovery phrase", "verify your card",
             "social security number", "confirm your bank details")
_HOSTISH = re.compile(r"\b(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)


def _host_ok(host: str) -> bool:
    if not host or "xn--" in host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return not any(host == s or host.endswith("." + s) for s in _SHORTENERS)


def _same_site(shown: str, real: str) -> bool:
    return shown == real or real.endswith("." + shown) or shown.endswith("." + real)


class _EmailScan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.urls, self.anchors = set(), [], []
        self._href, self._text = None, []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag.lower())
        self.urls += [v for k, v in attrs if k.lower() in ("href", "src") and v]
        if tag.lower() == "a":
            self._href = dict((k.lower(), v) for k, v in attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            self.anchors.append((self._href, "".join(self._text)))
            self._href, self._text = None, []


def _assert_safe_email(subject: str, html: str) -> None:
    scan = _EmailScan()
    scan.feed(html)
    if scan.tags & {"form", "input", "textarea", "select"}:
        raise ValueError("No forms or input fields in email (G2)")
    body = f"{subject}\n{html}".lower()
    for p in _CRED_ASK:
        if p in body:
            raise ValueError(f"Email asks the recipient for credentials: {p!r} (G2)")
    for url in scan.urls:
        low = url.strip().lower()
        if low.startswith(("mailto:", "tel:", "cid:", "#")):
            continue
        if not low.startswith("https://"):
            raise ValueError(f"Email links/assets must be absolute https: {url!r} (G3)")
        host = urlparse(low).hostname or ""
        if not _host_ok(host) or urlparse(low).username is not None:
            raise ValueError(f"Shortened, numeric-host or credential-bearing URL: {url!r} (G3)")
    for href, text in scan.anchors:
        real = urlparse(href.strip().lower()).hostname or ""
        if not real:
            continue
        for m in _HOSTISH.finditer(text):
            if not _same_site(m.group(1).lower(), real):
                raise ValueError(f"Anchor text {m.group(1)!r} != real link host {real!r} (G3)")


async def send_email(*, to: str, subject: str, html: str, reply_to: str | None = None) -> str | None:
    _assert_safe_email(subject, html)
    if not EMAIL_KEY:
        if EMAIL_DEV_ECHO:
            body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()
            logger.warning("EMAIL_DEV_ECHO (not sent) to=%s subject=%s\n  %s", to, subject, body)
            return "dev-echo"
        # HTTPException, not a bare raise: callers catch it and degrade gracefully.
        raise HTTPException(status_code=503, detail="Email is not configured on this server")
    payload = {"to": [to], "subject": subject, "html": html, "from_name": EMAIL_FROM_NAME}
    if reply_to or EMAIL_REPLY_TO:
        payload["contact_email"] = reply_to or EMAIL_REPLY_TO
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{EMAIL_BASE_URL}/api/v1/email/send",
                headers={"X-Email-Key": EMAIL_KEY},
                json=payload,
            )
        resp.raise_for_status()
        return resp.json().get("id")
    except httpx.HTTPStatusError as e:
        logger.error(f"Email send failed: {e.response.status_code} {e.response.text}")
        raise HTTPException(status_code=502, detail="Failed to send email")
    except Exception as e:
        logger.error(f"Email send error: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to send email")


def reset_code_email(first_name: str, code: str) -> str:
    from html import escape
    fn = escape(first_name or "there")
    return (
        f'<table role="presentation" width="100%" style="background:#080B0D">'
        f'<tr><td align="center" style="padding:28px 16px">'
        f'<table role="presentation" width="100%" style="max-width:440px;background:#10151A;'
        f'border:1px solid #1E293B;border-radius:14px">'
        f'<tr><td style="padding:28px;font-family:Arial,Helvetica,sans-serif;color:#E5E7EB">'
        f'<div style="font-weight:bold;font-size:24px;font-style:italic;color:#fff">'
        f'HYPERFIT<span style="color:#22E4E4">360</span></div>'
        f'<div style="color:#22E4E4;letter-spacing:3px;font-size:11px;margin-top:2px">SELF. CARE. CLUB.</div>'
        f'<h1 style="font-size:20px;color:#fff;margin:24px 0 8px">Reset your password</h1>'
        f'<p style="font-size:14px;line-height:20px;color:#9AA5B1;margin:0 0 20px">'
        f'Hi {fn}, use the code below in the {escape(EMAIL_FROM_NAME)} app to set a new password. '
        f'It expires in 15 minutes.</p>'
        f'<div style="background:#080B0D;border:1px solid #22E4E4;border-radius:12px;'
        f'text-align:center;padding:18px 0;margin-bottom:20px">'
        f'<span style="font-size:34px;font-weight:bold;letter-spacing:10px;color:#22E4E4">{escape(code)}</span></div>'
        f'<p style="font-size:12px;color:#5B6672;line-height:18px;margin:0">'
        f'If you did not request this, you can safely ignore this email. '
        f'{escape(EMAIL_FROM_NAME)} will never ask you for this code by email or phone.</p>'
        f'</td></tr></table></td></tr></table>'
    )
