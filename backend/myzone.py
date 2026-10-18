"""MyZone: OAuth connect and belt-data sync.

Members connect their own MyZone account; their moves then appear in
HYPERFIT360 instead of being typed in by hand.

The values below are MyZone's real published endpoints (docs.myzone.org), not
guesses. Each is still env-overridable so a change on their side does not need
a redeploy.

  MYZONE_CLIENT_ID
  MYZONE_CLIENT_SECRET
  MYZONE_REDIRECT_URI    defaults to <PUBLIC_BASE_URL>/api/member/myzone/callback

Two things about their API shape drive the code here:

* PKCE is required, so `authorize_url` returns a verifier the caller must keep
  until the callback and hand back to `exchange_code`.
* Moves are addressed by account, not by "me" - `GET /v1/moves/{accountId}` -
  so connecting has to resolve an accountId first and store it. The id is the
  access token's `sub` claim. `GET /v1/accounts` is reserved for the facility
  owner role and returns an empty list to a member's token (MyZone support,
  October 2026 - their docs did not say so at the time).

MyZone has no sandbox, and the starter tier allows 100 requests a minute and
50,000 a month across the whole gym. Both are the reason `list_moves` is
called behind a cache rather than on every screen focus.
"""
import base64
import hashlib
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

import httpx
import jwt
from dotenv import load_dotenv
from fastapi import HTTPException

import config

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.myzone")

AUTH_URL = os.environ.get("MYZONE_AUTH_URL") or "https://auth.myzone.org/authorize"
TOKEN_URL = os.environ.get("MYZONE_TOKEN_URL") or "https://auth.myzone.org/access_token"
REVOKE_URL = os.environ.get("MYZONE_REVOKE_URL") or "https://auth.myzone.org/revoke"
API_BASE = (os.environ.get("MYZONE_API_BASE") or "https://ext-api.myzone.org/v1").rstrip("/")

# read-only throughout: openid/profile identify the person, read:accounts resolves
# their accountId, and the two moves scopes cover sessions and heart rate.
SCOPE = os.environ.get("MYZONE_SCOPE") or "openid profile read:accounts read:moves read:moves:hr"

# Resolved once in config.py so a hosted deploy never falls back to localhost.
PUBLIC_BASE_URL = config.PUBLIC_BASE_URL
APP_WEB_URL = config.APP_WEB_URL

def _credential(name: str) -> str | None:
    """A credential with the whitespace a paste leaves behind removed.

    A secret mailed out and pasted into a hosting dashboard arrives wrapped
    across lines or with a newline on the end. Sent verbatim it is not the
    secret that was issued, and the provider answers invalid_client - which
    reads as "wrong secret" when the right one is sitting there with a line
    break in it. Surrounding quotes go too; dashboards invite them.
    """
    raw = os.environ.get(name)
    if raw is None:
        return None
    # Internal whitespace as well: an emailed secret wraps mid-value, and
    # base64url and hex credentials never legitimately contain a space.
    cleaned = "".join(raw.split()).strip('"\'')
    return cleaned or None


CLIENT_ID = _credential("MYZONE_CLIENT_ID")
CLIENT_SECRET = _credential("MYZONE_CLIENT_SECRET")
REDIRECT_URI = os.environ.get("MYZONE_REDIRECT_URI") or f"{PUBLIC_BASE_URL}/api/member/myzone/callback"

# How long a fetched list of moves is reused before going back to MyZone.
# Belt data lands minutes after a session, so a few minutes stale costs the
# member nothing and keeps the whole gym inside the monthly request budget.
CACHE_MINUTES = int(os.environ.get("MYZONE_CACHE_MINUTES") or 5)


class ProviderError(HTTPException):
    """A failure that carries what the provider said, not only what we show.

    `detail` is for the member, who is standing in a gym and wants a sentence.
    `upstream` is for the connection trail, where the provider's own error code
    is the entire diagnosis.
    """

    def __init__(self, status_code: int, detail: str, upstream: str = ""):
        super().__init__(status_code=status_code, detail=detail)
        self.upstream = upstream


def configured() -> bool:
    return bool(CLIENT_ID and CLIENT_SECRET)


def _require_config():
    if not configured():
        raise HTTPException(503, "MyZone is not configured on this server")


def status() -> dict:
    return {"configured": configured(), "api_base": API_BASE}


# The OAuth error codes that mean "your credentials are the problem".
_CLIENT_REFUSED = {"invalid_client", "unauthorized_client"}


def _verdict(r) -> dict:
    """What one token response says about our credentials.

    A pass has to look like OAuth. Judging by what a response is *not* lets an
    edge server's HTML error page count as success, which is how the first
    version of this check reported ok on a 403 from nginx.
    """
    body = (r.text or "")[:300]
    try:
        err = (r.json() or {}).get("error")
    except ValueError:
        return {"verdict": "unclear", "error": None, "body": body}
    if not err:
        # A 2xx here would be remarkable - the code was made up - but an answer
        # with no error is not a refusal either.
        return {"verdict": "pass" if r.status_code < 400 else "unclear",
                "error": None, "body": body}
    if err in _CLIENT_REFUSED:
        return {"verdict": "refused", "error": err, "body": body}
    # invalid_grant, invalid_request: our client was read and accepted, and only
    # the fake code was rejected. That is the result we want.
    return {"verdict": "pass", "error": err, "body": body}


def _shape(name: str) -> dict:
    """What is configured, described without disclosing it.

    Enough to spot a paste that went wrong - a short value, a line break, a
    stray quote - and not enough to reconstruct the secret.
    """
    raw = os.environ.get(name)
    if raw is None:
        return {"set": False}
    cleaned = "".join(raw.split()).strip('"\'')
    odd = sorted({c for c in cleaned if not (c.isalnum() or c in "-._~+/=")})
    return {
        "set": True,
        "length": len(cleaned),
        "had_whitespace": raw != raw.strip() or any(c.isspace() for c in raw),
        "had_quotes": raw.strip() != raw.strip().strip('"\''),
        "unexpected_characters": odd[:8],
    }


async def check_client_auth() -> dict:
    """Do our credentials authenticate, regardless of any member?

    Sends a token request with a code that cannot be real. MyZone answering
    invalid_grant means it accepted the client and rejected only the made-up
    code - which is the pass. invalid_client means it refused the credentials
    themselves, and no member will ever get through.

    Returns names and verdicts, never a secret.
    """
    if not configured():
        return {"ok": False, "reason": "MYZONE_CLIENT_ID / MYZONE_CLIENT_SECRET are not set"}

    payload = {"grant_type": "authorization_code", "code": "selftest-not-a-real-code",
               "redirect_uri": REDIRECT_URI, "code_verifier": new_verifier()}
    results = {}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            for how in AUTH_METHODS:
                r = await _post_token(client, how, payload)
                results[how] = {"status": r.status_code, **_verdict(r)}
    except httpx.HTTPError as e:
        return {"ok": False, "verdict": "unclear", "reason": f"could not reach MyZone: {e}"}

    passed = [how for how, v in results.items() if v["verdict"] == "pass"]
    refused = [how for how, v in results.items() if v["verdict"] == "refused"]

    if passed:
        verdict, reason = "pass", None
    elif refused:
        verdict = "refused"
        reason = ("MyZone refused our client id and secret. The secret on this server "
                  "does not match the one MyZone holds for this client - replace "
                  "MYZONE_CLIENT_SECRET and try again.")
    else:
        verdict = "unclear"
        reason = ("MyZone's token endpoint did not answer with OAuth at all. Something "
                  "in front of it is blocking the request before MyZone sees it - often "
                  "an allowlist of server addresses, which they would have to add ours "
                  "to.")

    return {
        "ok": verdict == "pass",
        "verdict": verdict,
        "auth_method_accepted": passed[0] if passed else None,
        "redirect_uri_sent": REDIRECT_URI,
        "scopes_requested": SCOPE,
        "reason": reason,
        # Shapes, not values: a secret that arrived by email and lost or gained
        # a character on the way shows up here.
        "client_id": _shape("MYZONE_CLIENT_ID"),
        "client_secret": _shape("MYZONE_CLIENT_SECRET"),
        "detail": results,
    }


# --- PKCE --------------------------------------------------------------------

def _b64url(raw: bytes) -> str:
    """base64url with no padding, which is what RFC 7636 asks for."""
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def new_verifier() -> str:
    return _b64url(secrets.token_bytes(32))


def challenge_for(verifier: str) -> str:
    return _b64url(hashlib.sha256(verifier.encode()).digest())


def authorize_url(state: str) -> tuple[str, str]:
    """Where the member approves the connection.

    Returns (url, code_verifier). The verifier never leaves our server - it has
    to be stored against the state and replayed at the callback, which is the
    whole point of PKCE.
    """
    _require_config()
    verifier = new_verifier()
    url = AUTH_URL + "?" + urlencode({
        "response_type": "code",
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPE,
        "state": state,
        "code_challenge": challenge_for(verifier),
        "code_challenge_method": "S256",
    })
    return url, verifier


# --- tokens ------------------------------------------------------------------

# The order to try client authentication in. MyZone takes the secret in the
# body and refuses Basic, which is the reverse of what RFC 6749 requires, so
# this is measured rather than assumed - see _token_request.
AUTH_METHODS = ("post", "basic")


def _basic_header() -> str:
    """RFC 6749 section 2.3.1: client id and secret, form-encoded, base64 in a
    Basic header."""
    from urllib.parse import quote
    raw = f"{quote(CLIENT_ID or '', safe='')}:{quote(CLIENT_SECRET or '', safe='')}"
    return "Basic " + base64.b64encode(raw.encode()).decode()


async def _post_token(client, how: str, payload: dict):
    """One token request, authenticated the named way."""
    if how == "basic":
        return await client.post(TOKEN_URL, data={"client_id": CLIENT_ID, **payload},
                                 headers={"Authorization": _basic_header()})
    return await client.post(TOKEN_URL, data={
        "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET, **payload})


async def _token_request(payload: dict) -> dict:
    """Exchange with MyZone, authenticating the way the spec requires first.

    MyZone only accepts the credentials in the request body. Measured, not
    assumed: with a valid secret the token endpoint answers client_secret_basic
    with 401 invalid_client and client_secret_post with a normal
    invalid_grant for a bad code. So post goes first here.

    That is worth recording, because RFC 6749 2.3.1 says the opposite - an
    authorization server MUST support Basic, and credentials in the body are
    NOT RECOMMENDED. MyZone does not. Chasing an invalid_client that turned out
    to be a wrong secret, I reordered these on the strength of the spec and was
    wrong about which one this provider wanted; only the fallback saved it.
    Trying Basic first cost a doomed round trip on every exchange and refresh.

    Basic stays as the fallback in case they later implement it and retire the
    body form.
    """
    _require_config()
    attempts: list[str] = []
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            for how in AUTH_METHODS:
                r = await _post_token(client, how, payload)
                if r.status_code < 400:
                    if how != "basic":
                        logger.info("myzone accepted client_secret_%s", how)
                    return with_expiry(r.json())
                attempts.append(f"{how}: HTTP {r.status_code} {r.text[:150]}")
                # Only a rejected *client* is worth retrying another way. A bad
                # code or an expired grant fails identically however we
                # authenticate, and retrying would just spend it twice.
                if '"invalid_client"' not in r.text and r.status_code != 401:
                    break
    except httpx.HTTPError as e:
        logger.error("could not reach MyZone: %s", e)
        raise HTTPException(503, "Could not reach MyZone, please try again")

    detail = " | ".join(attempts)
    logger.warning("myzone token request failed: %s", detail)
    raise ProviderError(502, "MyZone refused the connection",
                        f"token endpoint refused both auth methods -> {detail}"[:380])


def with_expiry(tok: dict) -> dict:
    """Turn the relative `expires_in` into an absolute timestamp.

    OAuth returns a lifetime in seconds; storing that verbatim makes it look
    permanently valid on the next read, so the token would never be refreshed.
    """
    tok = dict(tok)
    secs = tok.get("expires_in")
    if secs:
        try:
            tok["expires_at"] = int(datetime.now(timezone.utc).timestamp()) + int(secs)
        except (TypeError, ValueError):
            pass
    return tok


async def exchange_code(code: str, verifier: str) -> dict:
    return await _token_request({"grant_type": "authorization_code", "code": code,
                                 "redirect_uri": REDIRECT_URI, "code_verifier": verifier})


async def refresh_token(refresh: str) -> dict:
    return await _token_request({"grant_type": "refresh_token", "refresh_token": refresh})


async def revoke(token: str) -> bool:
    """Best effort: a member disconnecting must succeed locally regardless."""
    if not configured() or not token:
        return False
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(REVOKE_URL, data={
                "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET, "token": token})
        return r.status_code < 400
    except Exception as e:
        logger.warning("myzone revoke failed (ignored): %s", e)
        return False


def is_expired(expires_at: int | None) -> bool:
    """Refresh a minute early, so a token cannot lapse mid-request."""
    if not expires_at:
        return False
    return datetime.now(timezone.utc).timestamp() > (expires_at - 60)


# --- API ---------------------------------------------------------------------

async def _get(access_token: str, path: str, params: dict | None = None) -> dict:
    _require_config()
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(f"{API_BASE}{path}",
                                 headers={"Authorization": f"Bearer {access_token}"},
                                 params=params or {})
    except Exception as e:
        logger.error("could not reach MyZone: %s", e)
        raise HTTPException(503, "Could not reach MyZone, please try again")
    if r.status_code == 401:
        raise HTTPException(401, "MyZone access expired, please reconnect")
    if r.status_code == 429:
        # Their limit, not the member's fault - say so plainly.
        raise HTTPException(429, "MyZone is rate limiting us, please try again shortly")
    if r.status_code >= 400:
        logger.warning("myzone GET %s failed %s: %s", path, r.status_code, r.text[:200])
        raise ProviderError(502, "MyZone could not return your data",
                            f"GET {path} HTTP {r.status_code}: {r.text[:300]}")
    return r.json()


def account_name(acct: dict) -> str:
    parts = [acct.get("firstname"), acct.get("surname")]
    name = " ".join(p for p in parts if p).strip()
    return name or acct.get("nickname") or "MyZone account"


def describe(body) -> str:
    """What a response looks like, without saying what is in it.

    Field names are enough to tell a renamed id from a different envelope from
    an empty list. Values are somebody's name and gym, and belong nowhere near
    a diagnostics table.
    """
    if isinstance(body, list):
        first = body[0] if body and isinstance(body[0], dict) else None
        return (f"a list of {len(body)}"
                + (f", first item keys: {', '.join(sorted(first))}" if first else ""))
    if not isinstance(body, dict):
        return f"{type(body).__name__}"
    out = [f"top-level keys: {', '.join(sorted(body)) or '(none)'}"]
    # The paging counters, by value. They are integers, not anybody's details,
    # and they decide the diagnosis: total=0 means the account is genuinely not
    # visible to this token, while a total above zero with an empty page means
    # we asked for the wrong slice - which would be ours to fix, not theirs.
    counters = {k: body[k] for k in ("total", "count", "limit", "offset", "page")
                if isinstance(body.get(k), int)}
    if counters:
        out.append(", ".join(f"{k}={v}" for k, v in counters.items()))
    for key in ("items", "data", "accounts", "results"):
        seq = body.get(key)
        if isinstance(seq, list):
            out.append(f"{key}: {len(seq)} item(s)")
            if seq and isinstance(seq[0], dict):
                out.append(f"first {key} item keys: {', '.join(sorted(seq[0]))}")
            break
    return "; ".join(out)


# The field names MyZone might use for an account's id. The documented one
# first; the rest because a 200 with no accountId means it is called something
# else, and guessing one name at a time costs a member another sign-in.
ACCOUNT_ID_FIELDS = ("accountId", "account_id", "id", "userId", "user_id",
                     "memberId", "member_id")


def account_id_of(acct: dict) -> str | None:
    for field in ACCOUNT_ID_FIELDS:
        value = acct.get(field)
        if value not in (None, ""):
            return str(value)
    return None


async def check_account_access() -> dict:
    """Can this client see any accounts at all, with no member involved?

    Uses a client-credentials token, which needs nobody to sign in. The result
    separates the two explanations for the empty list a member gets:

      the client sees accounts  -> the client is attached to the facility, and
                                   the empty result is about the member's own
                                   token or its scopes
      the client sees none      -> the client is not tied to a facility, which
                                   is MyZone's to fix and the thing to show them

    Some providers do not allow client_credentials at all; that is reported as
    its own answer rather than dressed up as either conclusion.
    """
    if not configured():
        return {"ok": False, "verdict": "unconfigured"}

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await _post_token(client, AUTH_METHODS[0], {"grant_type": "client_credentials",
                                                            "scope": SCOPE})
    except httpx.HTTPError as e:
        return {"ok": False, "verdict": "unreachable", "detail": str(e)[:200]}

    if r.status_code >= 400:
        return {"ok": False, "verdict": "no_client_token",
                "detail": f"HTTP {r.status_code}: {r.text[:200]}",
                "note": "MyZone may not allow client_credentials for this client, "
                        "which tells us nothing either way about the facility."}

    token = (r.json() or {}).get("access_token")
    if not token:
        return {"ok": False, "verdict": "no_client_token",
                "detail": "token response carried no access_token"}

    try:
        body = await _get(token, "/accounts", {"limit": 5})
    except HTTPException as e:
        return {"ok": False, "verdict": "accounts_refused",
                "detail": getattr(e, "upstream", None) or str(e.detail)}

    shape = describe(body)
    items = body.get("items") if isinstance(body, dict) else None
    seen = len(items) if isinstance(items, list) else 0
    return {
        "ok": seen > 0,
        "verdict": "client_sees_accounts" if seen else "client_sees_none",
        "accounts_visible": seen,
        "shape": shape,
        "note": ("The client can read accounts, so the empty list a member gets is "
                 "about their own token or its scopes.") if seen else
                ("The client itself sees no accounts. That points at the client not "
                 "being attached to the facility - MyZone's to fix."),
    }


def token_claims(access_token: str | None) -> dict:
    """The claims inside a MyZone access token, read without verifying it.

    Only used to learn whose token it is. It came straight from MyZone's token
    endpoint over TLS, and MyZone checks its signature on every call we make
    with it, so a forged one gets nothing - verifying here would add nothing.
    """
    try:
        claims = jwt.decode(access_token or "", options={"verify_signature": False})
    except jwt.PyJWTError:
        return {}
    return claims if isinstance(claims, dict) else {}


def account_from_token(access_token: str | None) -> tuple[dict, str]:
    """The connected member's account, taken from their access token.

    Returns (account, shape) like an /accounts lookup would, so callers keep
    one path. The shape names the claims present, never their values.
    """
    claims = token_claims(access_token)
    if not claims:
        return {}, "access token is not a readable JWT"
    shape = f"access token claims: {', '.join(sorted(claims))}"
    sub = claims.get("sub")
    if sub in (None, ""):
        return {}, shape
    account = {"accountId": str(sub)}
    # The openid/profile scopes may add a name; the app shows it, nothing more.
    for field, claim in (("firstname", "given_name"), ("surname", "family_name"),
                         ("nickname", "name")):
        if claims.get(claim):
            account[field] = claims[claim]
    return account, shape


# How far back the session list reaches. /moves refuses a request with no
# `start` ("No provided start"), so a window is always sent.
MOVES_WINDOW_DAYS = int(os.environ.get("MYZONE_MOVES_DAYS") or 90)

# The date formats MyZone might want for start/end. Their docs did not say, and
# with no sandbox each wrong guess costs a member a failed screen - so they are
# tried in order and the first one MyZone accepts is remembered.
DATE_FORMATS = ("date", "datetime", "epoch")
_accepted_date_format: str | None = None


def moves_window(fmt: str, now: datetime | None = None) -> dict:
    """start/end for the last MOVES_WINDOW_DAYS, in one of DATE_FORMATS."""
    end = (now or datetime.now(timezone.utc)) + timedelta(days=1)
    start = end - timedelta(days=MOVES_WINDOW_DAYS + 1)
    if fmt == "date":
        return {"start": start.strftime("%Y-%m-%d"), "end": end.strftime("%Y-%m-%d")}
    if fmt == "datetime":
        return {"start": start.strftime("%Y-%m-%dT00:00:00Z"),
                "end": end.strftime("%Y-%m-%dT00:00:00Z")}
    return {"start": int(start.timestamp()), "end": int(end.timestamp())}


async def list_moves(access_token: str, account_id: str, limit: int = 30) -> list[dict]:
    """Recent belt sessions, newest first."""
    global _accepted_date_format
    order = ([_accepted_date_format] if _accepted_date_format else []) + \
            [f for f in DATE_FORMATS if f != _accepted_date_format]
    for i, fmt in enumerate(order):
        params = {"limit": max(1, min(limit, 100)), "offset": 0, **moves_window(fmt)}
        try:
            body = await _get(access_token, f"/moves/{account_id}", params)
        except ProviderError as e:
            # Only a 400 means "not that format"; anything else is a real failure.
            if "HTTP 400" in (e.upstream or "") and i + 1 < len(order):
                continue
            raise
        _accepted_date_format = fmt
        moves = body.get("items") or []
        return sorted(moves, key=lambda m: str(m.get("start") or ""), reverse=True)
    return []


def public_session(s: dict) -> dict:
    """Map one MyZone move onto the numbers the app shows.

    The primary names are MyZone's own; the alternatives are kept because the
    same mapper is used on cached documents written before this shape was known.
    """
    def pick(*names, default=None):
        for n in names:
            if s.get(n) not in (None, ""):
                return s[n]
        return default

    return {
        "id": str(pick("moveId", "id", "sessionId", "session_id", default="")),
        "date": pick("start", "date", "startDate", "start_time", "startTime"),
        "meps": pick("meps", "MEPs", "effortPoints", "effort_points", default=0),
        "effort": pick("avgEffort", "effort", "averageEffort", "avg_effort", default=0),
        "duration_min": pick("duration", "durationMinutes", "duration_min", default=0),
        "calories": pick("calories", "kcal", "caloriesBurned", default=0),
        "avg_hr": pick("avgHr", "avg_hr", default=None),
        "peak_hr": pick("peakHr", "peak_hr", default=None),
        "title": pick("title", default=None),
    }
