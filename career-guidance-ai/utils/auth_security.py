from __future__ import annotations

from datetime import datetime, timedelta

from extensions import db
from models.login_security_model import LoginSecurityState


def _get_or_create_state(key_type: str, key_value: str) -> LoginSecurityState:
    state = LoginSecurityState.query.filter_by(key_type=key_type, key_value=key_value).first()
    if state is None:
        state = LoginSecurityState(key_type=key_type, key_value=key_value)
        db.session.add(state)
        db.session.flush()
    return state


def consume_ip_login_attempt(ip_address: str, max_attempts: int, window_seconds: int) -> bool:
    now = datetime.utcnow()
    state = _get_or_create_state("ip", ip_address)

    if state.rate_window_started_at is None or (now - state.rate_window_started_at).total_seconds() > window_seconds:
        state.rate_window_started_at = now
        state.rate_window_count = 0

    if state.rate_window_count >= max_attempts:
        db.session.commit()
        return True

    state.rate_window_count += 1
    state.updated_at = now
    db.session.commit()
    return False


def is_email_locked(email: str) -> tuple[bool, int]:
    now = datetime.utcnow()
    state = LoginSecurityState.query.filter_by(key_type="email", key_value=email).first()
    if state is None or state.locked_until is None:
        return False, 0

    if now >= state.locked_until:
        state.locked_until = None
        state.failed_count = 0
        state.failed_window_started_at = None
        state.updated_at = now
        db.session.commit()
        return False, 0

    seconds_left = max(1, int((state.locked_until - now).total_seconds()))
    minutes_left = max(1, int((seconds_left + 59) / 60))
    return True, minutes_left


def record_failed_email_attempt(email: str, threshold: int, lockout_minutes: int) -> tuple[bool, int]:
    now = datetime.utcnow()
    state = _get_or_create_state("email", email)

    if state.failed_window_started_at is None or (now - state.failed_window_started_at).total_seconds() > lockout_minutes * 60:
        state.failed_window_started_at = now
        state.failed_count = 0

    state.failed_count += 1

    if state.failed_count >= threshold:
        state.locked_until = now + timedelta(minutes=lockout_minutes)
        state.failed_count = 0
        state.failed_window_started_at = now
        state.updated_at = now
        db.session.commit()
        return True, lockout_minutes

    remaining = max(0, threshold - state.failed_count)
    state.updated_at = now
    db.session.commit()
    return False, remaining


def clear_email_login_failures(email: str) -> None:
    state = LoginSecurityState.query.filter_by(key_type="email", key_value=email).first()
    if state is None:
        return

    state.failed_count = 0
    state.failed_window_started_at = None
    state.locked_until = None
    state.updated_at = datetime.utcnow()
    db.session.commit()
