from __future__ import annotations

import smtplib
from email.message import EmailMessage
from typing import Iterable

from flask import current_app


def _normalize_recipients(recipients: Iterable[str] | None) -> list[str]:
    normalized: list[str] = []
    for item in recipients or []:
        email = (item or "").strip()
        if email:
            normalized.append(email)
    return normalized


def send_email(subject: str, body: str, recipients: Iterable[str] | None) -> tuple[bool, str]:
    recipients_list = _normalize_recipients(recipients)
    if not recipients_list:
        return False, "no_recipients"

    if not current_app.config.get("MAIL_ENABLED", False):
        current_app.logger.info("Mail disabled. Subject '%s' to %s", subject, recipients_list)
        return False, "mail_disabled"

    sender = current_app.config.get("MAIL_SENDER") or current_app.config.get("MAIL_USERNAME")
    if not sender:
        return False, "missing_sender"

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = ", ".join(recipients_list)
    message.set_content(body)

    host = current_app.config.get("MAIL_SERVER")
    port = int(current_app.config.get("MAIL_PORT", 587))
    username = current_app.config.get("MAIL_USERNAME")
    password = current_app.config.get("MAIL_PASSWORD")
    use_tls = bool(current_app.config.get("MAIL_USE_TLS", True))
    use_ssl = bool(current_app.config.get("MAIL_USE_SSL", False))

    if not host:
        return False, "missing_mail_server"

    try:
        if use_ssl:
            with smtplib.SMTP_SSL(host, port, timeout=15) as smtp:
                if username and password:
                    smtp.login(username, password)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(host, port, timeout=15) as smtp:
                smtp.ehlo()
                if use_tls:
                    smtp.starttls()
                    smtp.ehlo()
                if username and password:
                    smtp.login(username, password)
                smtp.send_message(message)
    except Exception as exc:  # pragma: no cover - exercised by integration/manual runs
        current_app.logger.exception("Unable to send mail: %s", exc)
        return False, "send_failed"

    return True, "sent"


def send_new_application_notification(
    *,
    student_name: str,
    student_email: str,
    job_title: str,
    applied_at: str,
    application_status: str,
) -> tuple[bool, str]:
    recipient = current_app.config.get("ADMIN_NOTIFICATION_EMAIL", "").strip()
    if not recipient:
        return False, "missing_admin_notification_email"

    subject = f"New job application: {job_title}"
    body = (
        "A new job application has been submitted.\n\n"
        f"Student: {student_name}\n"
        f"Email: {student_email}\n"
        f"Job Title: {job_title}\n"
        f"Status: {application_status}\n"
        f"Applied At (UTC): {applied_at}\n"
    )

    return send_email(subject=subject, body=body, recipients=[recipient])


def send_password_reset_email(*, recipient_email: str, reset_url: str, expiry_minutes: int) -> tuple[bool, str]:
    subject = "Reset your Career Guidance password"
    body = (
        "We received a request to reset your password.\n\n"
        f"Reset link: {reset_url}\n"
        f"This link expires in {expiry_minutes} minutes.\n\n"
        "If you did not request this, you can safely ignore this email.\n"
    )
    return send_email(subject=subject, body=body, recipients=[recipient_email])
