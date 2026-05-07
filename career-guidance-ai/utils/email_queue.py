from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any, Iterable

from flask import current_app

from extensions import db
from models.email_queue_model import EmailQueueItem
from utils.email_service import send_email


TERMINAL_STATUSES = {"sent", "failed"}
DEFAULT_TERMINAL_ERRORS = {
    "no_recipients",
    "missing_sender",
    "missing_mail_server",
    "mail_disabled",
}


def enqueue_email(
    *,
    to_email: str,
    subject: str,
    body: str,
    payload: dict[str, Any] | None = None,
    commit: bool = True,
) -> EmailQueueItem:
    item = EmailQueueItem(
        to_email=to_email.strip(),
        subject=subject.strip(),
        body=body,
        payload_json=json.dumps(payload or {}, ensure_ascii=True, sort_keys=True),
        status="pending",
        dead_letter_reason=None,
        next_attempt_at=datetime.utcnow(),
    )
    db.session.add(item)
    if commit:
        db.session.commit()
    return item


def enqueue_new_application_notification(
    *,
    student_name: str,
    student_email: str,
    job_title: str,
    applied_at: str,
    application_status: str,
) -> tuple[bool, str]:
    recipient = (current_app.config.get("ADMIN_NOTIFICATION_EMAIL") or "").strip()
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

    enqueue_email(
        to_email=recipient,
        subject=subject,
        body=body,
        payload={
            "type": "new_application",
            "student_name": student_name,
            "student_email": student_email,
            "job_title": job_title,
            "application_status": application_status,
            "applied_at": applied_at,
        },
        commit=True,
    )
    return True, "queued"


def process_email_queue(limit: int = 20) -> dict[str, int]:
    limit = max(1, min(int(limit), 200))
    now = datetime.utcnow()

    pending_items: Iterable[EmailQueueItem] = (
        EmailQueueItem.query.filter(
            EmailQueueItem.status == "pending",
            EmailQueueItem.next_attempt_at <= now,
        )
        .order_by(EmailQueueItem.next_attempt_at.asc(), EmailQueueItem.created_at.asc(), EmailQueueItem.id.asc())
        .limit(limit)
        .all()
    )

    max_attempts = max(1, int(current_app.config.get("EMAIL_QUEUE_MAX_ATTEMPTS", 3)))
    base_backoff = max(5, int(current_app.config.get("EMAIL_QUEUE_BASE_BACKOFF_SECONDS", 30)))
    max_backoff = max(base_backoff, int(current_app.config.get("EMAIL_QUEUE_MAX_BACKOFF_SECONDS", 3600)))

    configured_terminal = current_app.config.get("EMAIL_QUEUE_TERMINAL_ERRORS")
    if isinstance(configured_terminal, (set, list, tuple)):
        terminal_errors = {str(item).strip() for item in configured_terminal if str(item).strip()}
    else:
        terminal_errors = set(DEFAULT_TERMINAL_ERRORS)

    processed = 0
    sent = 0
    failed = 0
    deferred = 0

    for item in pending_items:
        processed += 1
        item.attempts = int(item.attempts or 0) + 1

        ok, reason = send_email(item.subject, item.body, [item.to_email])
        if ok:
            item.status = "sent"
            item.sent_at = now
            item.last_error = None
            item.dead_letter_reason = None
            item.next_attempt_at = now
            sent += 1
            continue

        item.last_error = reason
        is_terminal = reason in terminal_errors
        exceeded_attempts = item.attempts >= max_attempts

        if is_terminal or exceeded_attempts:
            item.status = "failed"
            item.dead_letter_reason = reason if is_terminal else "max_attempts_reached"
            item.next_attempt_at = now
            failed += 1
            continue

        delay_seconds = min(max_backoff, base_backoff * (2 ** max(0, item.attempts - 1)))
        item.status = "pending"
        item.next_attempt_at = now + timedelta(seconds=delay_seconds)
        deferred += 1

    db.session.commit()
    return {
        "processed": processed,
        "sent": sent,
        "failed": failed,
        "deferred": deferred,
        "remaining_pending": EmailQueueItem.query.filter_by(status="pending").count(),
    }
