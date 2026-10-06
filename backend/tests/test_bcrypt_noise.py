"""Silencing passlib's bcrypt-version traceback, without muting passlib.

passlib 1.7.4 reads `bcrypt.__about__.__version__`, removed in bcrypt 4.1. It
catches the AttributeError itself - the message literally says "(trapped)" - so
password hashing is unaffected. What it leaves is a traceback at ERROR level on
every boot, which in a production log reads like a failure and buries the real
ones.

The risk in silencing it is silencing too much, so that is what these check.
"""
import logging

import security


def _record(name, msg):
    return logging.LogRecord(name=name, level=logging.ERROR, pathname=__file__,
                             lineno=1, msg=msg, args=(), exc_info=None)


def test_the_spurious_record_is_dropped():
    f = security._NoBcryptVersionNoise()
    assert f.filter(_record("passlib.handlers.bcrypt",
                            "(trapped) error reading bcrypt version")) is False


def test_everything_else_passlib_says_still_gets_through():
    """A blanket mute on that logger would hide real backend failures."""
    f = security._NoBcryptVersionNoise()
    for msg in ("bcrypt backend failed to load",
                "no backends available",
                "password truncated to 72 bytes",
                "error reading something else entirely"):
        assert f.filter(_record("passlib.handlers.bcrypt", msg)) is True, msg


def test_the_filter_is_attached_to_passlib_only():
    attached = logging.getLogger("passlib.handlers.bcrypt").filters
    assert any(isinstance(x, security._NoBcryptVersionNoise) for x in attached)
    # The root logger must not carry it, or it would apply to everything.
    assert not any(isinstance(x, security._NoBcryptVersionNoise)
                   for x in logging.getLogger().filters)


def test_hashing_still_works():
    """The whole point: this is cosmetic, and must stay cosmetic."""
    h = security.hash_password("Hyperfit9#")
    assert h.startswith("$2b$"), h[:8]
    assert len(h) == 60
    assert security.verify_password("Hyperfit9#", h) is True
    assert security.verify_password("wrong", h) is False


def test_two_hashes_of_one_password_differ():
    """bcrypt salts each hash; identical output would mean no salt."""
    a = security.hash_password("same-password")
    b = security.hash_password("same-password")
    assert a != b
    assert security.verify_password("same-password", a)
    assert security.verify_password("same-password", b)
