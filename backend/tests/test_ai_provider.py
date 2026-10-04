"""Which AI provider runs, and what happens when none is set up.

The club moved its AI spend from Anthropic to OpenAI. The code keeps both, so
the provider is a key on the host rather than a deploy - which makes the
selection rule the thing worth testing, because getting it wrong means either
the wrong account is billed or the feature silently stops.

`ai` reads its environment at import, so each case reloads the module with a
patched environment rather than trying to mutate it after the fact.
"""
import importlib
import os
import sys

import pytest


def load_ai(**env):
    """Import `ai` fresh with exactly this environment."""
    keep = {k: os.environ.get(k) for k in
            ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "AI_PROVIDER",
             "OPENAI_MODEL", "ANTHROPIC_MODEL")}
    try:
        for k in keep:
            os.environ.pop(k, None)
        for k, v in env.items():
            os.environ[k] = v
        sys.modules.pop("ai", None)
        return importlib.import_module("ai")
    finally:
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        # Leave the real module in place for anything importing it later.
        sys.modules.pop("ai", None)
        importlib.import_module("ai")


# ---- which provider runs -------------------------------------------------
def test_an_openai_key_alone_selects_openai():
    ai = load_ai(OPENAI_API_KEY="sk-test")
    assert ai.PROVIDER == "openai"
    assert ai.configured()


def test_an_anthropic_key_alone_still_works():
    """Kept rather than deleted, so the billing can move back without a deploy."""
    ai = load_ai(ANTHROPIC_API_KEY="sk-ant-test")
    assert ai.PROVIDER == "anthropic"
    assert ai.MODEL == ai.DEFAULT_ANTHROPIC_MODEL


def test_openai_wins_when_both_keys_are_set():
    ai = load_ai(OPENAI_API_KEY="sk-test", ANTHROPIC_API_KEY="sk-ant-test")
    assert ai.PROVIDER == "openai"


def test_ai_provider_overrides_that_default():
    ai = load_ai(OPENAI_API_KEY="sk-test", ANTHROPIC_API_KEY="sk-ant-test",
                 AI_PROVIDER="anthropic")
    assert ai.PROVIDER == "anthropic"


def test_asking_for_a_provider_with_no_key_falls_back_to_the_one_that_has_one():
    """Naming a provider you have not paid for should not take the feature down."""
    ai = load_ai(ANTHROPIC_API_KEY="sk-ant-test", AI_PROVIDER="openai")
    assert ai.PROVIDER == "anthropic"


def test_a_stray_ai_provider_value_is_ignored():
    ai = load_ai(OPENAI_API_KEY="sk-test", AI_PROVIDER="  OpenAI  ")
    assert ai.PROVIDER == "openai"
    ai = load_ai(OPENAI_API_KEY="sk-test", AI_PROVIDER="llama")
    assert ai.PROVIDER == "openai"


# ---- the model -----------------------------------------------------------
def test_the_model_follows_the_provider():
    ai = load_ai(OPENAI_API_KEY="sk-test", OPENAI_MODEL="some-model")
    assert ai.MODEL == "some-model"
    # The Anthropic override must not leak into an OpenAI call.
    ai = load_ai(OPENAI_API_KEY="sk-test", ANTHROPIC_MODEL="claude-whatever")
    assert ai.MODEL == ai.DEFAULT_OPENAI_MODEL


def test_status_names_the_provider_and_model():
    s = load_ai(OPENAI_API_KEY="sk-test", OPENAI_MODEL="m").status()
    assert s == {"configured": True, "provider": "openai", "model": "m"}


# ---- nothing configured --------------------------------------------------
def test_with_no_key_at_all_it_says_so_rather_than_crashing():
    """A 503 can be explained on screen. An exception from an SDK cannot."""
    from fastapi import HTTPException
    ai = load_ai()
    assert ai.PROVIDER is None
    assert not ai.configured()
    assert ai.status()["model"] is None
    with pytest.raises(HTTPException) as e:
        ai._get_client()
    assert e.value.status_code == 503


def test_an_empty_conversation_is_refused_before_any_api_call():
    # This suite has no pytest-asyncio, and one coroutine is not worth a new
    # dependency. asyncio.run is wrong here though: it closes the loop and
    # leaves none set, and the password-reset tests later in this worker call
    # get_event_loop() and fail. So run it on a loop of our own and put back
    # whatever was there.
    import asyncio

    from fastapi import HTTPException
    ai = load_ai(OPENAI_API_KEY="sk-test")

    try:
        previous = asyncio.get_event_loop_policy().get_event_loop()
    except RuntimeError:
        previous = None
    loop = asyncio.new_event_loop()
    try:
        with pytest.raises(HTTPException) as e:
            loop.run_until_complete(ai.converse("system", []))
        assert e.value.status_code == 400
    finally:
        loop.close()
        if previous is not None:
            asyncio.set_event_loop(previous)
