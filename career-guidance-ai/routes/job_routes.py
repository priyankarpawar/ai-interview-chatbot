from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from io import BytesIO

from flask import (
    Blueprint,
    jsonify,
    flash,
    make_response,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import func, or_

from extensions import db
from models.application_model import JobApplication
from models.application_timeline_model import ApplicationTimelineEvent
from models.audit_log_model import AuditLog
from models.email_queue_model import EmailQueueItem
from models.job_model import Job
from models.user_model import User
from routes import role_required
from utils.application_timeline import add_timeline_event
from utils.audit import log_audit_event
from utils.email_queue import process_email_queue
from utils.export_utils import build_csv_bytes, build_simple_text_pdf

job_bp = Blueprint("job", __name__, url_prefix="/admin")

APPLICATION_STATUSES = (
    "applied",
    "reviewed",
    "shortlisted",
    "interviewing",
    "rejected",
    "hired",
)

STATUS_TRANSITIONS = {
    "applied": {"applied", "reviewed", "rejected"},
    "reviewed": {"reviewed", "shortlisted", "rejected"},
    "shortlisted": {"shortlisted", "interviewing", "rejected"},
    "interviewing": {"interviewing", "hired", "rejected"},
    "rejected": {"rejected"},
    "hired": {"hired"},
}

WORK_MODE_OPTIONS = ("onsite", "remote", "hybrid")


def _parse_salary(value: str) -> Decimal | None:
    value = value.strip()
    if not value:
        return None
    try:
        parsed = Decimal(value)
    except InvalidOperation:
        return None
    if parsed < 0:
        return None
    return parsed


def _parse_int(raw_value: str | None, default: int, minimum: int = 1, maximum: int = 200) -> int:
    try:
        parsed = int((raw_value or "").strip())
    except (TypeError, ValueError):
        return default
    return min(max(parsed, minimum), maximum)


def _parse_datetime_local(raw_value: str | None) -> datetime | None:
    raw = (raw_value or "").strip()
    if not raw:
        return None

    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def _parse_date(raw_value: str | None) -> date | None:
    raw = (raw_value or "").strip()
    if not raw:
        return None

    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _wants_json_response() -> bool:
    accept = request.headers.get("Accept", "")
    return request.is_json or "application/json" in accept


def _safe_redirect_target(raw_target: str | None) -> str:
    target = (raw_target or "").strip()
    if target.startswith("/") and not target.startswith("//"):
        return target
    return ""


def _paginate_query(query, page: int, per_page: int) -> dict[str, object]:
    total = query.count()
    pages = max(1, (total + per_page - 1) // per_page) if total else 1
    page = min(max(1, page), pages)

    items = query.offset((page - 1) * per_page).limit(per_page).all()
    return {
        "items": items,
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": pages,
        "has_prev": page > 1,
        "has_next": page < pages,
        "prev_num": page - 1,
        "next_num": page + 1,
    }


def _build_application_status_counts() -> list[dict[str, object]]:
    rows = (
        db.session.query(JobApplication.status, func.count(JobApplication.id))
        .group_by(JobApplication.status)
        .all()
    )

    counts_by_status = {status: int(count) for status, count in rows}
    results = []
    for status in APPLICATION_STATUSES:
        results.append({"label": status.title(), "value": counts_by_status.get(status, 0)})
    return results


def _build_applications_by_job() -> list[dict[str, object]]:
    rows = (
        db.session.query(Job.job_title, func.count(JobApplication.id).label("applications"))
        .join(JobApplication, JobApplication.job_id == Job.id, isouter=True)
        .group_by(Job.id, Job.job_title)
        .order_by(func.count(JobApplication.id).desc(), Job.job_title.asc())
        .all()
    )

    return [{"label": title, "value": int(count)} for title, count in rows[:10]]


def _build_application_trend(days: int = 14) -> list[dict[str, object]]:
    days = max(1, min(days, 60))
    today = datetime.utcnow().date()

    applied_dates = [
        applied_at.date()
        for (applied_at,) in db.session.query(JobApplication.applied_at).all()
        if applied_at is not None
    ]

    date_counts: dict[date, int] = {}
    for day in applied_dates:
        date_counts[day] = date_counts.get(day, 0) + 1

    trend: list[dict[str, object]] = []
    for index in range(days - 1, -1, -1):
        day = today - timedelta(days=index)
        trend.append({"label": day.strftime("%d %b"), "value": date_counts.get(day, 0)})
    return trend


def _compute_chart_rows(chart_data: list[dict[str, object]]) -> list[dict[str, object]]:
    max_value = max((int(item["value"]) for item in chart_data), default=0)
    rows = []
    for item in chart_data:
        value = int(item["value"])
        width = 0
        if max_value > 0:
            width = int(round((value / max_value) * 100))
        rows.append({"label": item["label"], "value": value, "width": width})
    return rows


def _query_jobs_with_filters(job_query_text: str):
    jobs_query = Job.query
    if job_query_text:
        pattern = f"%{job_query_text}%"
        jobs_query = jobs_query.filter(
            or_(
                Job.job_title.ilike(pattern),
                Job.required_skills.ilike(pattern),
                Job.experience_level.ilike(pattern),
                Job.location.ilike(pattern),
                Job.work_mode.ilike(pattern),
                Job.company_type.ilike(pattern),
            )
        )

    return jobs_query.order_by(Job.created_at.desc(), Job.id.desc())


def _query_applications_with_filters(app_query_text: str):
    applications_query = (
        db.session.query(JobApplication, User, Job)
        .join(User, User.id == JobApplication.student_id)
        .join(Job, Job.id == JobApplication.job_id)
    )

    if app_query_text:
        pattern = f"%{app_query_text}%"
        applications_query = applications_query.filter(
            or_(
                User.name.ilike(pattern),
                User.email.ilike(pattern),
                Job.job_title.ilike(pattern),
                JobApplication.status.ilike(pattern),
                JobApplication.admin_notes.ilike(pattern),
                JobApplication.rejected_reason.ilike(pattern),
            )
        )

    return applications_query.order_by(JobApplication.applied_at.desc(), JobApplication.id.desc())


def _query_audit_logs_with_filters(
    audit_query_text: str,
    audit_action: str,
    audit_entity_type: str,
    audit_actor: str,
    audit_from: str,
    audit_to: str,
):
    query = (
        db.session.query(AuditLog, User)
        .join(User, User.id == AuditLog.actor_user_id, isouter=True)
    )

    if audit_query_text:
        pattern = f"%{audit_query_text}%"
        query = query.filter(
            or_(
                AuditLog.action.ilike(pattern),
                AuditLog.entity_type.ilike(pattern),
                AuditLog.entity_id.ilike(pattern),
                AuditLog.ip_address.ilike(pattern),
                AuditLog.metadata_json.ilike(pattern),
                User.email.ilike(pattern),
            )
        )

    if audit_action:
        query = query.filter(AuditLog.action == audit_action)

    if audit_entity_type:
        query = query.filter(AuditLog.entity_type == audit_entity_type)

    if audit_actor:
        query = query.filter(User.email.ilike(f"%{audit_actor}%"))

    from_date = _parse_date(audit_from)
    if from_date is not None:
        query = query.filter(AuditLog.created_at >= datetime.combine(from_date, datetime.min.time()))

    to_date = _parse_date(audit_to)
    if to_date is not None:
        next_day = to_date + timedelta(days=1)
        query = query.filter(AuditLog.created_at < datetime.combine(next_day, datetime.min.time()))

    return query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())


@job_bp.route("/jobs", methods=["GET", "POST"])
@login_required
@role_required("admin")
def manage_jobs():
    if request.method == "POST":
        job_title = request.form.get("job_title", "").strip()
        required_skills = request.form.get("required_skills", "").strip()
        min_salary = _parse_salary(request.form.get("min_salary", ""))
        max_salary = _parse_salary(request.form.get("max_salary", ""))
        experience_level = request.form.get("experience_level", "").strip()
        location = request.form.get("location", "").strip()
        work_mode = request.form.get("work_mode", "").strip().lower()
        company_type = request.form.get("company_type", "").strip()

        if not job_title or not required_skills or not experience_level:
            flash("Job title, required skills and experience level are required.", "danger")
            return redirect(url_for("job.manage_jobs"))

        if min_salary is None or max_salary is None:
            flash("Min and max salary must be valid numeric values.", "danger")
            return redirect(url_for("job.manage_jobs"))

        if min_salary > max_salary:
            flash("Min salary cannot be greater than max salary.", "danger")
            return redirect(url_for("job.manage_jobs"))

        if work_mode and work_mode not in WORK_MODE_OPTIONS:
            flash("Work mode must be one of: onsite, remote, hybrid.", "danger")
            return redirect(url_for("job.manage_jobs"))

        job = Job(
            job_title=job_title,
            required_skills=required_skills,
            min_salary=min_salary,
            max_salary=max_salary,
            experience_level=experience_level,
            location=location or None,
            work_mode=work_mode or None,
            company_type=company_type or None,
        )
        db.session.add(job)
        db.session.commit()
        log_audit_event(
            action="admin.job.create",
            entity_type="job",
            entity_id=job.id,
            metadata={"job_title": job_title},
        )
        flash("Job role added successfully.", "success")
        return redirect(url_for("job.manage_jobs"))

    job_query_text = request.args.get("job_q", "").strip()
    app_query_text = request.args.get("app_q", "").strip()
    audit_query_text = request.args.get("audit_q", "").strip()
    audit_action = request.args.get("audit_action", "").strip()
    audit_entity_type = request.args.get("audit_entity_type", "").strip()
    audit_actor = request.args.get("audit_actor", "").strip()
    audit_from = request.args.get("audit_from", "").strip()
    audit_to = request.args.get("audit_to", "").strip()

    job_page = _parse_int(request.args.get("job_page"), default=1)
    app_page = _parse_int(request.args.get("app_page"), default=1)
    audit_page = _parse_int(request.args.get("audit_page"), default=1)
    per_page = _parse_int(request.args.get("per_page"), default=10, minimum=5, maximum=50)

    jobs_query = _query_jobs_with_filters(job_query_text)
    applications_query = _query_applications_with_filters(app_query_text)
    audit_query = _query_audit_logs_with_filters(
        audit_query_text,
        audit_action,
        audit_entity_type,
        audit_actor,
        audit_from,
        audit_to,
    )

    jobs_page = _paginate_query(jobs_query, page=job_page, per_page=per_page)
    applications_page = _paginate_query(applications_query, page=app_page, per_page=per_page)
    audit_logs_page = _paginate_query(audit_query, page=audit_page, per_page=per_page)

    application_counts = {
        job_id: count
        for job_id, count in (
            db.session.query(JobApplication.job_id, func.count(JobApplication.id))
            .group_by(JobApplication.job_id)
            .all()
        )
    }

    total_applications = db.session.query(func.count(JobApplication.id)).scalar() or 0

    applications_by_job = _compute_chart_rows(_build_applications_by_job())
    applications_by_status = _compute_chart_rows(_build_application_status_counts())
    applications_trend = _compute_chart_rows(_build_application_trend(days=14))

    timeline_events = (
        db.session.query(ApplicationTimelineEvent, JobApplication, User, Job)
        .join(JobApplication, JobApplication.id == ApplicationTimelineEvent.application_id)
        .join(User, User.id == JobApplication.student_id)
        .join(Job, Job.id == JobApplication.job_id)
        .order_by(ApplicationTimelineEvent.created_at.desc())
        .limit(80)
        .all()
    )

    email_queue_counts = {
        status: count
        for status, count in (
            db.session.query(EmailQueueItem.status, func.count(EmailQueueItem.id))
            .group_by(EmailQueueItem.status)
            .all()
        )
    }

    available_audit_actions = [
        row[0]
        for row in db.session.query(AuditLog.action)
        .distinct()
        .order_by(AuditLog.action.asc())
        .all()
        if row[0]
    ]
    available_audit_entity_types = [
        row[0]
        for row in db.session.query(AuditLog.entity_type)
        .filter(AuditLog.entity_type.isnot(None))
        .distinct()
        .order_by(AuditLog.entity_type.asc())
        .all()
        if row[0]
    ]

    return render_template(
        "job_admin.html",
        jobs=jobs_page["items"],
        user=current_user,
        application_counts=application_counts,
        recent_applications=applications_page["items"],
        total_applications=total_applications,
        application_statuses=APPLICATION_STATUSES,
        job_query_text=job_query_text,
        app_query_text=app_query_text,
        per_page=per_page,
        job_pagination=jobs_page,
        application_pagination=applications_page,
        applications_by_job=applications_by_job,
        applications_by_status=applications_by_status,
        applications_trend=applications_trend,
        timeline_events=timeline_events,
        audit_logs=audit_logs_page["items"],
        audit_pagination=audit_logs_page,
        audit_query_text=audit_query_text,
        audit_action=audit_action,
        audit_entity_type=audit_entity_type,
        audit_actor=audit_actor,
        audit_from=audit_from,
        audit_to=audit_to,
        available_audit_actions=available_audit_actions,
        available_audit_entity_types=available_audit_entity_types,
        email_queue_counts=email_queue_counts,
    )


@job_bp.route("/jobs/<int:job_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_job(job_id: int):
    job = Job.query.get_or_404(job_id)
    title = job.job_title
    db.session.delete(job)
    db.session.commit()
    log_audit_event(
        action="admin.job.delete",
        entity_type="job",
        entity_id=job_id,
        metadata={"job_title": title},
    )
    flash("Job deleted successfully.", "success")

    redirect_to = _safe_redirect_target(request.form.get("redirect_to"))
    if redirect_to:
        return redirect(redirect_to)
    return redirect(url_for("job.manage_jobs"))


@job_bp.route("/applications/<int:application_id>/status", methods=["POST"])
@login_required
@role_required("admin")
def update_application_status(application_id: int):
    application = JobApplication.query.get_or_404(application_id)

    new_status = (request.form.get("status") or "").strip().lower()
    admin_notes = (request.form.get("admin_notes") or "").strip()
    rejected_reason = (request.form.get("rejected_reason") or "").strip()
    interview_at_raw = request.form.get("interview_at", "")

    if request.is_json:
        payload = request.get_json(silent=True) or {}
        new_status = str(payload.get("status", new_status)).strip().lower()
        admin_notes = str(payload.get("admin_notes", admin_notes)).strip()
        rejected_reason = str(payload.get("rejected_reason", rejected_reason)).strip()
        interview_at_raw = payload.get("interview_at", interview_at_raw)

    if new_status not in APPLICATION_STATUSES:
        message = "Invalid status value."
        if _wants_json_response():
            return jsonify({"status": "error", "message": message}), 400
        flash(message, "danger")
        return redirect(url_for("job.manage_jobs"))

    old_status = (application.status or "applied").strip().lower()
    allowed_transitions = STATUS_TRANSITIONS.get(old_status, {old_status})
    if new_status not in allowed_transitions:
        allowed_text = ", ".join(sorted(allowed_transitions))
        message = f"Invalid status transition from '{old_status}' to '{new_status}'. Allowed: {allowed_text}."
        if _wants_json_response():
            return jsonify({"status": "error", "message": message}), 400
        flash(message, "danger")
        return redirect(url_for("job.manage_jobs"))

    parsed_interview_at = _parse_datetime_local(str(interview_at_raw))
    if str(interview_at_raw).strip() and parsed_interview_at is None:
        message = "Invalid interview date format."
        if _wants_json_response():
            return jsonify({"status": "error", "message": message}), 400
        flash(message, "danger")
        return redirect(url_for("job.manage_jobs"))

    old_notes = application.admin_notes or ""
    old_interview_at = application.interview_at
    old_rejected_reason = application.rejected_reason or ""

    application.status = new_status
    application.admin_notes = admin_notes or None
    application.interview_at = parsed_interview_at
    application.rejected_reason = rejected_reason or None

    if old_status != new_status:
        add_timeline_event(
            application_id=application.id,
            event_type="status_changed",
            from_status=old_status,
            to_status=new_status,
            note=f"Status changed from {old_status} to {new_status}.",
            actor_user_id=current_user.id,
        )

    if old_notes != (admin_notes or ""):
        add_timeline_event(
            application_id=application.id,
            event_type="notes_updated",
            from_status=new_status,
            to_status=new_status,
            note=admin_notes or "Notes cleared.",
            actor_user_id=current_user.id,
        )

    if old_interview_at != parsed_interview_at:
        interview_note = "Interview schedule cleared."
        if parsed_interview_at is not None:
            interview_note = f"Interview scheduled at {parsed_interview_at.isoformat(sep=' ')}"
        add_timeline_event(
            application_id=application.id,
            event_type="interview_schedule_updated",
            from_status=new_status,
            to_status=new_status,
            note=interview_note,
            actor_user_id=current_user.id,
        )

    if old_rejected_reason != (rejected_reason or ""):
        reason_note = rejected_reason or "Rejection reason cleared."
        add_timeline_event(
            application_id=application.id,
            event_type="rejection_reason_updated",
            from_status=new_status,
            to_status=new_status,
            note=reason_note,
            actor_user_id=current_user.id,
        )

    db.session.commit()
    log_audit_event(
        action="admin.application.update",
        entity_type="job_application",
        entity_id=application.id,
        metadata={
            "old_status": old_status,
            "status": new_status,
            "interview_at": parsed_interview_at.isoformat() if parsed_interview_at else None,
            "has_admin_notes": bool(admin_notes),
            "has_rejected_reason": bool(rejected_reason),
        },
    )

    message = "Application updated successfully."
    if _wants_json_response():
        return jsonify(
            {
                "status": "ok",
                "message": message,
                "application": {
                    "id": application.id,
                    "status": application.status,
                    "job_id": application.job_id,
                    "student_id": application.student_id,
                    "interview_at": application.interview_at.isoformat() if application.interview_at else None,
                    "admin_notes": application.admin_notes,
                    "rejected_reason": application.rejected_reason,
                },
            }
        )

    flash(message, "success")
    redirect_to = _safe_redirect_target(request.form.get("redirect_to"))
    if redirect_to:
        return redirect(redirect_to)
    return redirect(url_for("job.manage_jobs"))


@job_bp.route("/email-queue/process", methods=["POST"])
@login_required
@role_required("admin")
def process_email_queue_route():
    max_items = _parse_int(request.form.get("limit") or request.args.get("limit"), default=20, minimum=1, maximum=200)
    result = process_email_queue(limit=max_items)

    log_audit_event(
        action="admin.email_queue.process",
        entity_type="email_queue",
        entity_id="batch",
        metadata=result,
    )

    if _wants_json_response():
        return jsonify({"status": "ok", **result})

    flash(
        (
            f"Email queue processed: {result['processed']} checked, {result['sent']} sent, "
            f"{result['failed']} failed, {result.get('deferred', 0)} deferred."
        ),
        "info",
    )

    redirect_to = _safe_redirect_target(request.form.get("redirect_to"))
    if redirect_to:
        return redirect(redirect_to)
    return redirect(url_for("job.manage_jobs"))


@job_bp.route("/reports/jobs.csv", methods=["GET"])
@login_required
@role_required("admin")
def export_jobs_csv():
    job_query_text = request.args.get("job_q", "").strip()
    jobs = _query_jobs_with_filters(job_query_text).all()

    rows = [
        (
            job.id,
            job.job_title,
            job.required_skills,
            float(job.min_salary),
            float(job.max_salary),
            job.experience_level,
            job.location or "",
            job.work_mode or "",
            job.company_type or "",
            job.created_at.isoformat() if job.created_at else "",
        )
        for job in jobs
    ]
    payload = build_csv_bytes(
        headers=[
            "id",
            "job_title",
            "required_skills",
            "min_salary",
            "max_salary",
            "experience_level",
            "location",
            "work_mode",
            "company_type",
            "created_at",
        ],
        rows=rows,
    )

    log_audit_event(
        action="admin.report.export_jobs_csv",
        entity_type="report",
        entity_id="jobs.csv",
        metadata={"rows": len(rows), "job_query": job_query_text},
    )

    response = make_response(payload)
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = "attachment; filename=jobs_report.csv"
    return response


@job_bp.route("/reports/applications.csv", methods=["GET"])
@login_required
@role_required("admin")
def export_applications_csv():
    app_query_text = request.args.get("app_q", "").strip()
    applications = _query_applications_with_filters(app_query_text).all()

    rows = [
        (
            application.id,
            student.name,
            student.email,
            job.job_title,
            application.status,
            application.admin_notes or "",
            application.interview_at.isoformat() if application.interview_at else "",
            application.rejected_reason or "",
            application.applied_at.isoformat() if application.applied_at else "",
        )
        for application, student, job in applications
    ]
    payload = build_csv_bytes(
        headers=[
            "application_id",
            "student_name",
            "student_email",
            "job_title",
            "status",
            "admin_notes",
            "interview_at",
            "rejected_reason",
            "applied_at",
        ],
        rows=rows,
    )

    log_audit_event(
        action="admin.report.export_applications_csv",
        entity_type="report",
        entity_id="applications.csv",
        metadata={"rows": len(rows), "app_query": app_query_text},
    )

    response = make_response(payload)
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = "attachment; filename=applications_report.csv"
    return response


@job_bp.route("/reports/applications.pdf", methods=["GET"])
@login_required
@role_required("admin")
def export_applications_pdf():
    app_query_text = request.args.get("app_q", "").strip()
    applications = _query_applications_with_filters(app_query_text).all()

    lines = [
        (
            f"#{application.id} | {student.name} | {student.email} | {job.job_title} | "
            f"{application.status} | interview={application.interview_at} | applied={application.applied_at}"
        )
        for application, student, job in applications
    ]
    if not lines:
        lines = ["No application records found for current filters."]

    pdf_bytes = build_simple_text_pdf("Applications Report", lines)

    log_audit_event(
        action="admin.report.export_applications_pdf",
        entity_type="report",
        entity_id="applications.pdf",
        metadata={"rows": len(lines), "app_query": app_query_text},
    )

    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name="applications_report.pdf",
    )


@job_bp.route("/reports/audit-logs.csv", methods=["GET"])
@login_required
@role_required("admin")
def export_audit_logs_csv():
    audit_query_text = request.args.get("audit_q", "").strip()
    audit_action = request.args.get("audit_action", "").strip()
    audit_entity_type = request.args.get("audit_entity_type", "").strip()
    audit_actor = request.args.get("audit_actor", "").strip()
    audit_from = request.args.get("audit_from", "").strip()
    audit_to = request.args.get("audit_to", "").strip()

    query = _query_audit_logs_with_filters(
        audit_query_text,
        audit_action,
        audit_entity_type,
        audit_actor,
        audit_from,
        audit_to,
    )
    logs = query.all()

    rows = [
        (
            log.id,
            log.created_at.isoformat() if log.created_at else "",
            actor.email if actor else "system",
            log.actor_role or "",
            log.action,
            log.entity_type or "",
            log.entity_id or "",
            log.ip_address or "",
            log.metadata_json or "",
        )
        for log, actor in logs
    ]

    payload = build_csv_bytes(
        headers=[
            "id",
            "created_at",
            "actor_email",
            "actor_role",
            "action",
            "entity_type",
            "entity_id",
            "ip_address",
            "metadata_json",
        ],
        rows=rows,
    )

    log_audit_event(
        action="admin.report.export_audit_logs_csv",
        entity_type="report",
        entity_id="audit_logs.csv",
        metadata={
            "rows": len(rows),
            "audit_query": audit_query_text,
            "audit_action": audit_action,
            "audit_entity_type": audit_entity_type,
            "audit_actor": audit_actor,
            "audit_from": audit_from,
            "audit_to": audit_to,
        },
    )

    response = make_response(payload)
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = "attachment; filename=audit_logs_report.csv"
    return response
