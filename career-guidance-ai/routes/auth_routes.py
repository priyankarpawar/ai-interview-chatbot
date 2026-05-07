from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from extensions import db
from models.login_security_model import LoginSecurityState
from models.password_reset_model import PasswordResetToken
from models.user_model import User
from utils.audit import log_audit_event
from utils.email_service import send_password_reset_email

auth_bp = Blueprint("auth", __name__)


def _redirect_by_role(user: User):
    if user.role == "admin":
        return redirect(url_for("job.manage_jobs"))
    return redirect(url_for("student.dashboard"))


def _client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.remote_addr or "unknown"


def _security_state(key_type: str, key_value: str, *, create: bool = True) -> LoginSecurityState | None:
    normalized_type = (key_type or "").strip().lower()
    normalized_value = (key_value or "").strip().lower()
    if not normalized_type or not normalized_value:
        return None

    state = LoginSecurityState.query.filter_by(
        key_type=normalized_type,
        key_value=normalized_value,
    ).first()
    if state is None and create:
        state = LoginSecurityState(key_type=normalized_type, key_value=normalized_value)
        db.session.add(state)
        db.session.flush()
    return state


def _is_rate_limited() -> bool:
    attempts = max(1, int(current_app.config.get("LOGIN_RATE_LIMIT_ATTEMPTS", 20)))
    window_seconds = max(1, int(current_app.config.get("LOGIN_RATE_LIMIT_WINDOW_SECONDS", 300)))

    state = _security_state("ip", _client_ip(), create=True)
    if state is None:
        return False

    now = datetime.utcnow()
    if (
        state.rate_window_started_at is None
        or (now - state.rate_window_started_at).total_seconds() > window_seconds
    ):
        state.rate_window_started_at = now
        state.rate_window_count = 0

    if int(state.rate_window_count or 0) >= attempts:
        db.session.commit()
        return True

    state.rate_window_count = int(state.rate_window_count or 0) + 1
    db.session.commit()
    return False


def _is_account_locked(email: str) -> tuple[bool, int]:
    state = _security_state("email", email, create=False)
    if state is None or state.locked_until is None:
        return False, 0

    now = datetime.utcnow()
    if now >= state.locked_until:
        state.locked_until = None
        db.session.commit()
        return False, 0

    seconds_left = max(1, int((state.locked_until - now).total_seconds()))
    minutes_left = max(1, int((seconds_left + 59) / 60))
    return True, minutes_left


def _record_failed_login(email: str) -> tuple[bool, int]:
    threshold = max(1, int(current_app.config.get("LOGIN_LOCKOUT_THRESHOLD", 5)))
    lockout_minutes = max(1, int(current_app.config.get("LOGIN_LOCKOUT_MINUTES", 15)))

    state = _security_state("email", email, create=True)
    if state is None:
        return False, threshold

    now = datetime.utcnow()
    failed_window_seconds = lockout_minutes * 60
    if (
        state.failed_window_started_at is None
        or (now - state.failed_window_started_at).total_seconds() > failed_window_seconds
    ):
        state.failed_window_started_at = now
        state.failed_count = 0

    state.failed_count = int(state.failed_count or 0) + 1

    if int(state.failed_count) >= threshold:
        state.locked_until = now + timedelta(minutes=lockout_minutes)
        state.failed_count = 0
        db.session.commit()
        return True, lockout_minutes

    remaining = max(0, threshold - int(state.failed_count))
    db.session.commit()
    return False, remaining


def _clear_failed_logins(email: str) -> None:
    state = _security_state("email", email, create=False)
    if state is None:
        return

    state.failed_count = 0
    state.failed_window_started_at = None
    state.locked_until = None
    db.session.commit()


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _issue_password_reset_token(user: User) -> str:
    expiry_minutes = max(1, int(current_app.config.get("PASSWORD_RESET_TOKEN_MINUTES", 30)))
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)

    db.session.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used_at.is_(None),
    ).update({"used_at": datetime.utcnow()}, synchronize_session=False)

    db.session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.utcnow() + timedelta(minutes=expiry_minutes),
        )
    )
    db.session.commit()
    return raw_token


def _find_valid_reset_token(raw_token: str) -> PasswordResetToken | None:
    token_hash = _hash_token(raw_token)
    record = PasswordResetToken.query.filter_by(token_hash=token_hash).first()
    if record is None:
        return None
    if record.is_used or record.is_expired():
        return None
    return record


@auth_bp.route("/")
def home():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)
    return redirect(url_for("auth.login"))


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("Name, email and password are required.", "danger")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "danger")
            return render_template("register.html")

        user = User(name=name, email=email, role="student")
        user.set_password(password)

        try:
            db.session.add(user)
            db.session.commit()
            log_audit_event(
                action="auth.register",
                entity_type="user",
                entity_id=user.id,
                actor_user_id=user.id,
                actor_role=user.role,
                metadata={"email": user.email},
            )
        except IntegrityError:
            db.session.rollback()
            flash("Email already exists. Please use another email.", "danger")
            return render_template("register.html")

        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    if request.method == "POST":
        if _is_rate_limited():
            flash("Too many login attempts from this network. Please try again in a few minutes.", "danger")
            return render_template("login.html")

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"

        if email:
            locked, minutes_left = _is_account_locked(email)
            if locked:
                flash(f"Account is temporarily locked. Try again in {minutes_left} minute(s).", "danger")
                return render_template("login.html")

        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            if email:
                just_locked, remaining = _record_failed_login(email)
                if just_locked:
                    flash("Too many failed attempts. Account locked for 15 minutes.", "danger")
                else:
                    flash(
                        f"Invalid email or password. {remaining} attempt(s) remaining before lockout.",
                        "danger",
                    )
            else:
                flash("Invalid email or password.", "danger")
            return render_template("login.html")

        _clear_failed_logins(email)
        login_user(user, remember=remember)
        log_audit_event(
            action="auth.login",
            entity_type="user",
            entity_id=user.id,
            actor_user_id=user.id,
            actor_role=user.role,
            metadata={"email": user.email},
        )
        flash("Login successful.", "success")
        return _redirect_by_role(user)

    return render_template("login.html")


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        generic_msg = "If the email exists, a password reset link has been sent."

        if not email:
            flash("Please provide your registered email address.", "danger")
            return render_template("forgot_password.html")

        user = User.query.filter_by(email=email).first()
        debug_reset_url = ""

        if user is not None:
            raw_token = _issue_password_reset_token(user)
            reset_link = url_for("auth.reset_password", token=raw_token, _external=True)
            expiry_minutes = max(1, int(current_app.config.get("PASSWORD_RESET_TOKEN_MINUTES", 30)))
            sent, reason = send_password_reset_email(
                recipient_email=user.email,
                reset_url=reset_link,
                expiry_minutes=expiry_minutes,
            )
            log_audit_event(
                action="auth.password_reset.request",
                entity_type="user",
                entity_id=user.id,
                actor_user_id=user.id,
                actor_role=user.role,
                metadata={"mail_status": reason},
            )
            if not sent and reason == "mail_disabled":
                debug_reset_url = reset_link
            elif not sent:
                current_app.logger.warning("Password reset email not sent: %s", reason)

        flash(generic_msg, "info")
        if debug_reset_url:
            flash(f"Mail is disabled. Use this local reset link: {debug_reset_url}", "warning")

        return redirect(url_for("auth.login"))

    return render_template("forgot_password.html")


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    token_record = _find_valid_reset_token(token)
    if token_record is None:
        flash("Reset link is invalid or expired. Request a new one.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "danger")
            return render_template("reset_password.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("reset_password.html")

        user = token_record.user
        user.set_password(password)

        now = datetime.utcnow()
        token_record.used_at = now
        db.session.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.id != token_record.id,
        ).update({"used_at": now}, synchronize_session=False)

        db.session.commit()
        _clear_failed_logins(user.email)
        log_audit_event(
            action="auth.password_reset.complete",
            entity_type="user",
            entity_id=user.id,
            actor_user_id=user.id,
            actor_role=user.role,
        )

        flash("Password has been reset. You can now log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("reset_password.html")


@auth_bp.route("/logout")
@login_required
def logout():
    user_id = current_user.id
    user_role = current_user.role
    logout_user()
    log_audit_event(
        action="auth.logout",
        entity_type="user",
        entity_id=user_id,
        actor_user_id=user_id,
        actor_role=user_role,
    )
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
