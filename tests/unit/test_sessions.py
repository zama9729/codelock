from __future__ import annotations

import time

from codelock.protection.sessions import SessionStore, UnlockDuration


def test_once_session_consumed() -> None:
    store = SessionStore()
    store.create("proj", UnlockDuration.ONCE)
    first = store.consume_if_once("proj")
    assert first is not None
    assert store.get_active("proj") is None


def test_timed_session_expires(monkeypatch) -> None:
    store = SessionStore()
    session = store.create("proj", UnlockDuration.MINUTES_5)
    assert session.is_active()
    session.expires_monotonic = time.monotonic() - 1
    assert store.get_active("proj") is None


def test_until_close_stays_until_lock() -> None:
    store = SessionStore()
    store.create("proj", UnlockDuration.UNTIL_CLOSE)
    assert store.get_active("proj") is not None
    store.lock("proj")
    assert store.get_active("proj") is None


def test_clock_rollback_does_not_extend() -> None:
    store = SessionStore()
    session = store.create("proj", UnlockDuration.MINUTES_5)
    # Monotonic expiry is independent of wall clock.
    assert session.expires_monotonic is not None
    session.expires_monotonic = time.monotonic() - 0.01
    assert session.is_active() is False
