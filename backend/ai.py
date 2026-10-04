"""Claude, called directly through Anthropic's own SDK.

This replaces the Emergent platform's LLM wrapper, so the account, the key and
the billing are all HYPERFIT360's rather than a third party's.

Config:
  ANTHROPIC_API_KEY   from console.anthropic.com
  ANTHROPIC_MODEL     optional override; defaults to Claude Sonnet 5

Used in staff- or cache-facing places rather than as a member chatbot:
  - coach reply suggestions on a weekly check-in
  - draft sample meal plans, cached per plan and calorie level
  - the trainer's assistant, which is multi-turn and staff-only

Unset the key and both degrade honestly: the caller gets a 503 it can explain,
not a crash.
"""
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.ai")

API_KEY = os.environ.get("ANTHROPIC_API_KEY")
# Sonnet, not Opus: these are short coach-facing drafts a human reviews,
# and Opus costs several times more for no visible gain here.
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5")

# One client for the process. Building it per request would open a new
# connection pool every time.
_client = None


def configured() -> bool:
    return bool(API_KEY)


def status() -> dict:
    return {"configured": configured(), "model": MODEL}


def _get_client():
    global _client
    if not configured():
        raise HTTPException(503, "AI features are not set up on this server")
    if _client is None:
        import anthropic
        _client = anthropic.AsyncAnthropic(api_key=API_KEY)
    return _client


async def _ask(system: str, messages: list[dict], max_tokens: int) -> str:
    """Send a conversation and return the reply text.

    Errors are translated rather than surfaced raw: an Anthropic outage or a
    billing problem is ours to explain, and its message should never reach a
    member verbatim.
    """
    import anthropic

    client = _get_client()
    try:
        resp = await client.messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
        )
    except anthropic.AuthenticationError:
        logger.error("Anthropic rejected the API key")
        raise HTTPException(503, "AI features are misconfigured on this server")
    except anthropic.RateLimitError:
        logger.warning("Anthropic rate limit hit")
        raise HTTPException(503, "The AI is busy right now, please try again shortly")
    except anthropic.APIStatusError as e:
        logger.error("Anthropic returned %s: %s", e.status_code, e.message)
        raise HTTPException(502, "The AI service had a problem, please try again")
    except anthropic.APIConnectionError:
        logger.error("could not reach Anthropic")
        raise HTTPException(503, "Could not reach the AI service, please try again")

    # A refusal is a normal 200 response, not an exception, so it has to be
    # checked before the content is read.
    if resp.stop_reason == "refusal":
        logger.warning("Claude declined the request")
        raise HTTPException(422, "The AI could not answer that request")

    return "".join(b.text for b in resp.content if b.type == "text").strip()


async def complete(system: str, prompt: str, max_tokens: int = 4000) -> str:
    """One request, one answer."""
    return await _ask(system, [{"role": "user", "content": prompt}], max_tokens)


async def converse(system: str, messages: list[dict], max_tokens: int = 2000) -> str:
    """A conversation, so a follow-up question knows what was already asked.

    `messages` alternate user and assistant, oldest first, exactly as the
    Messages API expects them.
    """
    if not messages:
        raise HTTPException(400, "Nothing to answer")
    return await _ask(system, messages, max_tokens)
