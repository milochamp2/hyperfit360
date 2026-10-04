"""The language model behind the app's drafting features, OpenAI or Anthropic.

The club has OpenAI credit, so OpenAI is what runs. Anthropic is kept rather
than deleted: it works, it was here first, and swapping provider should be a key
on the host rather than a code change next time the billing moves.

Config:
  OPENAI_API_KEY      from platform.openai.com   -> provider "openai"
  OPENAI_MODEL        which model to call (see MODEL_NOTE below)
  ANTHROPIC_API_KEY   from console.anthropic.com -> provider "anthropic"
  ANTHROPIC_MODEL     optional override
  AI_PROVIDER         "openai" or "anthropic", when both keys are set

Whichever key is present wins; OpenAI first when both are. Set neither and
every feature degrades honestly - the caller gets a 503 it can explain on
screen, not a crash.

Used in staff- or cache-facing places rather than as a member chatbot:
  - coach reply suggestions on a weekly check-in
  - draft sample meal plans, cached per plan and calorie level
  - the trainer's assistant, which is multi-turn and staff-only
"""
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.ai")

OPENAI_KEY = os.environ.get("OPENAI_API_KEY")
ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY")

# OpenAI's lineup turns over quickly and the model id is the part most likely to
# go stale, so it is configuration rather than a constant. If this default is no
# longer a model on the account, the API says so and _ask turns that into a
# message naming OPENAI_MODEL, instead of a generic failure nobody can action.
MODEL_NOTE = "Set OPENAI_MODEL to a model your account can call."
DEFAULT_OPENAI_MODEL = "gpt-5.6-terra"

# Sonnet, not Opus: these are short drafts a human reviews, and Opus costs
# several times more for no visible gain here.
DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5"


def _provider() -> str | None:
    """Which service to call, from whichever key is actually set."""
    choice = (os.environ.get("AI_PROVIDER") or "").strip().lower()
    if choice == "openai" and OPENAI_KEY:
        return "openai"
    if choice == "anthropic" and ANTHROPIC_KEY:
        return "anthropic"
    if OPENAI_KEY:
        return "openai"
    if ANTHROPIC_KEY:
        return "anthropic"
    return None


PROVIDER = _provider()
MODEL = (os.environ.get("OPENAI_MODEL", DEFAULT_OPENAI_MODEL) if PROVIDER == "openai"
         else os.environ.get("ANTHROPIC_MODEL", DEFAULT_ANTHROPIC_MODEL) if PROVIDER == "anthropic"
         else None)

# One client for the process. Building it per request would open a new
# connection pool every time.
_client = None


def configured() -> bool:
    return PROVIDER is not None


def status() -> dict:
    return {"configured": configured(), "provider": PROVIDER, "model": MODEL}


def _get_client():
    global _client
    if not configured():
        raise HTTPException(503, "AI features are not set up on this server")
    if _client is None:
        if PROVIDER == "openai":
            import openai
            _client = openai.AsyncOpenAI(api_key=OPENAI_KEY)
        else:
            import anthropic
            _client = anthropic.AsyncAnthropic(api_key=ANTHROPIC_KEY)
    return _client


async def _ask_openai(system: str, messages: list[dict], max_tokens: int) -> str:
    import openai

    client = _get_client()
    # OpenAI takes the system prompt as the first message rather than its own
    # argument, which is the only shape difference that matters here.
    payload = [{"role": "system", "content": system}] + messages

    async def send(token_arg: str):
        return await client.chat.completions.create(
            model=MODEL, messages=payload, **{token_arg: max_tokens})

    try:
        try:
            resp = await send("max_completion_tokens")
        except openai.BadRequestError as e:
            # Older models take max_tokens and reject max_completion_tokens;
            # newer ones do the reverse. Which one this is depends on the model
            # someone configured, so try the other rather than fail on it.
            if "max_tokens" not in str(e):
                raise
            resp = await send("max_tokens")
    except openai.AuthenticationError:
        logger.error("OpenAI rejected the API key")
        raise HTTPException(503, "AI features are misconfigured on this server")
    except openai.PermissionDeniedError:
        logger.error("OpenAI refused this model for this account: %s", MODEL)
        raise HTTPException(503, f"This account cannot use the model {MODEL}. {MODEL_NOTE}")
    except openai.NotFoundError:
        logger.error("OpenAI does not know the model %s", MODEL)
        raise HTTPException(503, f"The model {MODEL} does not exist. {MODEL_NOTE}")
    except openai.RateLimitError as e:
        # A spent balance arrives as a 429 as well, and "try again shortly" is
        # wrong advice for one. The distinction is in the error code.
        if "insufficient_quota" in str(e):
            logger.error("OpenAI quota exhausted")
            raise HTTPException(503, "The AI account is out of credit")
        logger.warning("OpenAI rate limit hit")
        raise HTTPException(503, "The AI is busy right now, please try again shortly")
    except openai.BadRequestError as e:
        logger.error("OpenAI rejected the request: %s", e)
        raise HTTPException(502, "The AI service could not handle that request")
    except openai.APIStatusError as e:
        logger.error("OpenAI returned %s: %s", e.status_code, e)
        raise HTTPException(502, "The AI service had a problem, please try again")
    except openai.APIConnectionError:
        logger.error("could not reach OpenAI")
        raise HTTPException(503, "Could not reach the AI service, please try again")

    choice = resp.choices[0]
    # A refusal is a normal 200, not an exception, so it is checked before the
    # content is read.
    if getattr(choice.message, "refusal", None) or choice.finish_reason == "content_filter":
        logger.warning("OpenAI declined the request")
        raise HTTPException(422, "The AI could not answer that request")
    return (choice.message.content or "").strip()


async def _ask_anthropic(system: str, messages: list[dict], max_tokens: int) -> str:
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

    if resp.stop_reason == "refusal":
        logger.warning("Claude declined the request")
        raise HTTPException(422, "The AI could not answer that request")

    return "".join(b.text for b in resp.content if b.type == "text").strip()


async def _ask(system: str, messages: list[dict], max_tokens: int) -> str:
    """Send a conversation and return the reply text.

    Errors are translated rather than surfaced raw: an outage, a spent balance
    or a misconfigured model is ours to explain, and the provider's own wording
    should never reach a member verbatim.
    """
    if PROVIDER == "openai":
        return await _ask_openai(system, messages, max_tokens)
    if PROVIDER == "anthropic":
        return await _ask_anthropic(system, messages, max_tokens)
    raise HTTPException(503, "AI features are not set up on this server")


async def complete(system: str, prompt: str, max_tokens: int = 4000) -> str:
    """One request, one answer."""
    return await _ask(system, [{"role": "user", "content": prompt}], max_tokens)


async def converse(system: str, messages: list[dict], max_tokens: int = 2000) -> str:
    """A conversation, so a follow-up question knows what was already asked.

    `messages` alternate user and assistant, oldest first. Both providers take
    that same shape; only the system prompt is passed differently, which _ask
    handles.
    """
    if not messages:
        raise HTTPException(400, "Nothing to answer")
    return await _ask(system, messages, max_tokens)
