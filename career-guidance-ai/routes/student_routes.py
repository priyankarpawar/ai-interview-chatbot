from decimal import Decimal, InvalidOperation

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import joinedload

from extensions import db
from models.application_model import JobApplication
from models.job_model import Job
from models.student_model import StudentProfile
from routes import role_required
from utils.application_timeline import add_timeline_event
from utils.audit import log_audit_event
from utils.email_queue import enqueue_new_application_notification

student_bp = Blueprint("student", __name__, url_prefix="/student")


def _wants_json_response() -> bool:
    accept = request.headers.get("Accept", "")
    return request.is_json or "application/json" in accept


def _parse_optional_salary(value: str | None) -> Decimal | None:
    raw = (value or "").strip()
    if not raw:
        return None
    try:
        salary = Decimal(raw)
    except InvalidOperation:
        return None
    if salary < 0:
        return None
    return salary


def _ensure_profile_schema_compat() -> None:
    """Best-effort fallback to backfill legacy student profile columns."""
    if db.engine.dialect.name != "mysql":
        return

    inspector = inspect(db.engine)
    if "student_profiles" not in inspector.get_table_names():
        return

    existing_columns = {col["name"] for col in inspector.get_columns("student_profiles")}
    alter_clauses = []

    if "education" not in existing_columns:
        alter_clauses.append("ADD COLUMN education VARCHAR(150) NULL")
    if "branch" not in existing_columns:
        alter_clauses.append("ADD COLUMN branch VARCHAR(120) NULL")
    if "skills" not in existing_columns:
        alter_clauses.append("ADD COLUMN skills TEXT NULL")
    if "interests" not in existing_columns:
        alter_clauses.append("ADD COLUMN interests TEXT NULL")
    if "experience_level" not in existing_columns:
        alter_clauses.append("ADD COLUMN experience_level VARCHAR(50) NULL")
    if "preferred_role" not in existing_columns:
        alter_clauses.append("ADD COLUMN preferred_role VARCHAR(120) NULL")
    if "preferred_location" not in existing_columns:
        alter_clauses.append("ADD COLUMN preferred_location VARCHAR(120) NULL")
    if "preferred_work_mode" not in existing_columns:
        alter_clauses.append("ADD COLUMN preferred_work_mode VARCHAR(30) NULL")
    if "preferred_company_type" not in existing_columns:
        alter_clauses.append("ADD COLUMN preferred_company_type VARCHAR(50) NULL")
    if "preferred_min_salary" not in existing_columns:
        alter_clauses.append("ADD COLUMN preferred_min_salary DECIMAL(12, 2) NULL")

    if "highest_education" in existing_columns:
        alter_clauses.append("MODIFY COLUMN highest_education VARCHAR(120) NULL")
    if "institution" in existing_columns:
        alter_clauses.append("MODIFY COLUMN institution VARCHAR(180) NULL")
    if "graduation_year" in existing_columns:
        alter_clauses.append("MODIFY COLUMN graduation_year INT NULL")
    if "technical_skills" in existing_columns:
        alter_clauses.append("MODIFY COLUMN technical_skills TEXT NULL")

    if alter_clauses:
        db.session.execute(text(f"ALTER TABLE student_profiles {', '.join(alter_clauses)}"))
        db.session.commit()

    current_columns = {col["name"] for col in inspect(db.engine).get_columns("student_profiles")}

    if "highest_education" in current_columns and "education" in current_columns:
        db.session.execute(
            text(
                "UPDATE student_profiles "
                "SET education = highest_education "
                "WHERE education IS NULL OR education = ''"
            )
        )
    if "technical_skills" in current_columns and "skills" in current_columns:
        db.session.execute(
            text(
                "UPDATE student_profiles "
                "SET skills = technical_skills "
                "WHERE skills IS NULL OR skills = ''"
            )
        )
    if "branch" in current_columns:
        db.session.execute(
            text(
                "UPDATE student_profiles "
                "SET branch = 'Not Specified' "
                "WHERE branch IS NULL OR branch = ''"
            )
        )
    if "experience_level" in current_columns:
        db.session.execute(
            text(
                "UPDATE student_profiles "
                "SET experience_level = 'beginner' "
                "WHERE experience_level IS NULL OR experience_level = ''"
            )
        )

    db.session.commit()


def _load_profile_for_current_user() -> StudentProfile | None:
    try:
        return StudentProfile.query.filter_by(user_id=current_user.id).first()
    except SQLAlchemyError:
        db.session.rollback()
        _ensure_profile_schema_compat()
        return StudentProfile.query.filter_by(user_id=current_user.id).first()


def _upsert_profile(
    profile_data: StudentProfile | None,
    education: str,
    branch: str,
    skills: str,
    interests: str,
    experience_level: str,
    preferred_role: str,
    preferred_location: str,
    preferred_work_mode: str,
    preferred_company_type: str,
    preferred_min_salary: Decimal | None,
) -> None:
    if profile_data is None:
        profile_data = StudentProfile(user_id=current_user.id)
        db.session.add(profile_data)

    profile_data.education = education
    profile_data.branch = branch
    profile_data.skills = skills
    profile_data.interests = interests
    profile_data.experience_level = experience_level
    profile_data.preferred_role = preferred_role
    profile_data.preferred_location = preferred_location or None
    profile_data.preferred_work_mode = preferred_work_mode or None
    profile_data.preferred_company_type = preferred_company_type or None
    profile_data.preferred_min_salary = preferred_min_salary


def _load_student_applications(student_id: int, limit: int = 100) -> list[tuple[JobApplication, Job]]:
    return (
        db.session.query(JobApplication, Job)
        .options(joinedload(JobApplication.timeline_events))
        .join(Job, Job.id == JobApplication.job_id)
        .filter(JobApplication.student_id == student_id)
        .order_by(JobApplication.applied_at.desc())
        .limit(limit)
        .all()
    )


@student_bp.route("/dashboard")
@login_required
@role_required("student")
def dashboard():
    try:
        profile = _load_profile_for_current_user()
        applications = _load_student_applications(current_user.id)
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to load profile data right now. Please try again.", "danger")
        profile = None
        applications = []

    return render_template(
        "dashboard.html",
        user=current_user,
        profile=profile,
        applications=applications,
    )


@student_bp.route("/profile", methods=["GET", "POST"])
@login_required
@role_required("student")
def profile():
    try:
        profile_data = _load_profile_for_current_user()
    except SQLAlchemyError:
        db.session.rollback()
        flash("Profile schema issue detected. Please contact admin or retry.", "danger")
        profile_data = None

    if request.method == "POST":
        education = request.form.get("education", "").strip()
        branch = request.form.get("branch", "").strip()
        skills = request.form.get("skills", "").strip()
        interests = request.form.get("interests", "").strip()
        experience_level = request.form.get("experience_level", "").strip()
        preferred_role = request.form.get("preferred_role", "").strip()
        preferred_location = request.form.get("preferred_location", "").strip()
        preferred_work_mode = request.form.get("preferred_work_mode", "").strip().lower()
        preferred_company_type = request.form.get("preferred_company_type", "").strip()
        preferred_min_salary = _parse_optional_salary(request.form.get("preferred_min_salary"))

        if not education or not branch or not skills or not experience_level:
            flash("Education, branch, skills and experience level are required.", "danger")
            return render_template("student_profile.html", profile=profile_data)

        raw_min_salary = (request.form.get("preferred_min_salary") or "").strip()
        if raw_min_salary and preferred_min_salary is None:
            flash("Preferred minimum salary must be a valid positive number.", "danger")
            return render_template("student_profile.html", profile=profile_data)

        _upsert_profile(
            profile_data,
            education,
            branch,
            skills,
            interests,
            experience_level,
            preferred_role,
            preferred_location,
            preferred_work_mode,
            preferred_company_type,
            preferred_min_salary,
        )

        try:
            db.session.commit()
            log_audit_event(
                action="student.profile.upsert",
                entity_type="student_profile",
                entity_id=current_user.id,
                metadata={
                    "preferred_role": preferred_role,
                    "experience_level": experience_level,
                    "preferred_location": preferred_location,
                    "preferred_work_mode": preferred_work_mode,
                    "preferred_company_type": preferred_company_type,
                    "preferred_min_salary": str(preferred_min_salary) if preferred_min_salary is not None else None,
                },
            )
        except SQLAlchemyError:
            db.session.rollback()
            try:
                _ensure_profile_schema_compat()
                retry_profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
                _upsert_profile(
                    retry_profile,
                    education,
                    branch,
                    skills,
                    interests,
                    experience_level,
                    preferred_role,
                    preferred_location,
                    preferred_work_mode,
                    preferred_company_type,
                    preferred_min_salary,
                )
                db.session.commit()
            except SQLAlchemyError:
                db.session.rollback()
                flash("Unable to save profile right now. Please try again.", "danger")
                return render_template("student_profile.html", profile=profile_data)

        flash("Profile updated successfully.", "success")
        return redirect(url_for("student.dashboard"))

    return render_template("student_profile.html", profile=profile_data)


@student_bp.route("/jobs/<int:job_id>/apply", methods=["POST"])
@login_required
@role_required("student")
def apply_job(job_id: int):
    profile = _load_profile_for_current_user()
    if profile is None:
        message = "Complete your profile before applying for jobs."
        if _wants_json_response():
            return jsonify({"status": "error", "message": message}), 400
        flash(message, "danger")
        return redirect(url_for("student.profile"))

    job = db.session.get(Job, job_id)
    if job is None:
        message = "Job not found."
        if _wants_json_response():
            return jsonify({"status": "error", "message": message}), 404
        flash(message, "danger")
        return redirect(url_for("student.dashboard"))

    existing = JobApplication.query.filter_by(job_id=job_id, student_id=current_user.id).first()
    if existing is not None:
        message = "You have already applied for this job."
        if _wants_json_response():
            return jsonify({"status": "error", "message": message}), 409
        flash(message, "warning")
        return redirect(url_for("student.dashboard"))

    application = JobApplication(job_id=job.id, student_id=current_user.id, status="applied")
    db.session.add(application)

    try:
        db.session.flush()
        add_timeline_event(
            application_id=application.id,
            event_type="application_created",
            to_status="applied",
            note="Application submitted by student.",
            actor_user_id=current_user.id,
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        message = "You have already applied for this job."
        if _wants_json_response():
            return jsonify({"status": "error", "message": message}), 409
        flash(message, "warning")
        return redirect(url_for("student.dashboard"))
    except SQLAlchemyError:
        db.session.rollback()
        message = "Unable to submit application right now. Please try again."
        if _wants_json_response():
            return jsonify({"status": "error", "message": message}), 500
        flash(message, "danger")
        return redirect(url_for("student.dashboard"))

    enqueue_new_application_notification(
        student_name=current_user.name,
        student_email=current_user.email,
        job_title=job.job_title,
        applied_at=application.applied_at.isoformat(),
        application_status=application.status,
    )

    log_audit_event(
        action="student.application.submit",
        entity_type="job_application",
        entity_id=application.id,
        metadata={"job_id": job.id, "job_title": job.job_title},
    )

    message = f"Application submitted for {job.job_title}."
    if _wants_json_response():
        return jsonify(
            {
                "status": "ok",
                "message": message,
                "application": {
                    "id": application.id,
                    "job_id": job.id,
                    "student_id": current_user.id,
                    "status": application.status,
                    "applied_at": application.applied_at.isoformat(),
                },
            }
        )

    flash(message, "success")
    return redirect(url_for("student.dashboard"))
