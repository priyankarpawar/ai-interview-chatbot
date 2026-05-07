import os
import secrets

from flask import Flask, abort, flash, redirect, request, session, url_for
from flask_login import current_user
from sqlalchemy import inspect, text

from config import Config
from extensions import db, login_manager, migrate


def _is_mysql_dialect() -> bool:
    return db.engine.dialect.name == "mysql"


def _ensure_student_profile_compat_schema() -> None:
    """Backfill legacy student_profiles schema to current model columns."""
    if not _is_mysql_dialect():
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


def _ensure_jobs_compat_schema() -> None:
    """Backfill legacy jobs schema to include fields required by current model."""
    if not _is_mysql_dialect():
        return

    inspector = inspect(db.engine)
    if "jobs" not in inspector.get_table_names():
        return

    existing_columns = {col["name"] for col in inspector.get_columns("jobs")}
    alter_clauses = []

    if "created_at" not in existing_columns:
        alter_clauses.append(
            "ADD COLUMN created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP"
        )
    if "location" not in existing_columns:
        alter_clauses.append("ADD COLUMN location VARCHAR(120) NULL")
    if "work_mode" not in existing_columns:
        alter_clauses.append("ADD COLUMN work_mode VARCHAR(30) NULL")
    if "company_type" not in existing_columns:
        alter_clauses.append("ADD COLUMN company_type VARCHAR(50) NULL")

    if alter_clauses:
        db.session.execute(text(f"ALTER TABLE jobs {', '.join(alter_clauses)}"))

    if "experience_level" in existing_columns or "experience_level" in {
        col["name"] for col in inspect(db.engine).get_columns("jobs")
    }:
        db.session.execute(
            text(
                "UPDATE jobs "
                "SET experience_level = 'beginner' "
                "WHERE experience_level IS NULL OR experience_level = ''"
            )
        )

    db.session.commit()


def _ensure_job_applications_compat_schema() -> None:
    """Backfill legacy job_applications schema to current model fields."""
    if not _is_mysql_dialect():
        return

    inspector = inspect(db.engine)
    if "job_applications" not in inspector.get_table_names():
        return

    existing_columns = {col["name"] for col in inspector.get_columns("job_applications")}
    alter_clauses = []

    if "admin_notes" not in existing_columns:
        alter_clauses.append("ADD COLUMN admin_notes TEXT NULL")
    if "interview_at" not in existing_columns:
        alter_clauses.append("ADD COLUMN interview_at DATETIME NULL")
    if "rejected_reason" not in existing_columns:
        alter_clauses.append("ADD COLUMN rejected_reason TEXT NULL")
    if "updated_at" not in existing_columns:
        alter_clauses.append(
            "ADD COLUMN updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"
        )

    if alter_clauses:
        db.session.execute(text(f"ALTER TABLE job_applications {', '.join(alter_clauses)}"))
        db.session.commit()


def _ensure_email_queue_compat_schema() -> None:
    """Backfill email queue table for retry scheduling and dead-letter fields."""
    if not _is_mysql_dialect():
        return

    inspector = inspect(db.engine)
    if "email_queue" not in inspector.get_table_names():
        return

    existing_columns = {col["name"] for col in inspector.get_columns("email_queue")}
    alter_clauses = []

    if "dead_letter_reason" not in existing_columns:
        alter_clauses.append("ADD COLUMN dead_letter_reason VARCHAR(120) NULL")
    if "next_attempt_at" not in existing_columns:
        alter_clauses.append("ADD COLUMN next_attempt_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP")

    if alter_clauses:
        db.session.execute(text(f"ALTER TABLE email_queue {', '.join(alter_clauses)}"))

    db.session.execute(
        text(
            "UPDATE email_queue "
            "SET next_attempt_at = COALESCE(next_attempt_at, created_at, CURRENT_TIMESTAMP)"
        )
    )
    db.session.commit()


def _ensure_csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def _is_csrf_exempt_endpoint(endpoint: str | None) -> bool:
    if not endpoint:
        return False
    return endpoint == "static" or endpoint.endswith(".static")


def _extract_csrf_token_from_request() -> str:
    token = request.form.get("csrf_token", "")
    if token:
        return token
    return request.headers.get("X-CSRF-Token", "") or request.headers.get("X-CSRFToken", "")


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    from models.application_model import JobApplication  # noqa: F401
    from models.application_timeline_model import ApplicationTimelineEvent  # noqa: F401
    from models.audit_log_model import AuditLog  # noqa: F401
    from models.email_queue_model import EmailQueueItem  # noqa: F401
    from models.interview_attempt_model import InterviewPrepAttempt  # noqa: F401
    from models.job_model import Job  # noqa: F401
    from models.learning_progress_model import LearningPathProgress  # noqa: F401
    from models.login_security_model import LoginSecurityState  # noqa: F401
    from models.password_reset_model import PasswordResetToken  # noqa: F401
    from models.student_model import StudentProfile  # noqa: F401
    from models.user_model import User  # noqa: F401

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @login_manager.unauthorized_handler
    def handle_unauthorized():
        flash("Please log in to continue.", "warning")
        return redirect(url_for("auth.login"))

    @app.context_processor
    def inject_csrf_token():
        return {"csrf_token": _ensure_csrf_token}

    @app.before_request
    def enforce_csrf():
        if not app.config.get("CSRF_ENABLED", True):
            return None

        if request.method in {"GET", "HEAD", "OPTIONS", "TRACE"}:
            return None

        if _is_csrf_exempt_endpoint(request.endpoint):
            return None

        expected_token = _ensure_csrf_token()
        received_token = _extract_csrf_token_from_request()
        if not received_token or received_token != expected_token:
            abort(400, description="Invalid or missing CSRF token.")

        return None

    from routes.ai_routes import ai_bp
    from routes.auth_routes import auth_bp
    from routes.job_routes import job_bp
    from routes.student_routes import student_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(job_bp)
    app.register_blueprint(ai_bp)

    @app.route("/health")
    def health():
        return {"status": "ok"}

    @app.route("/dashboard")
    def dashboard_redirect():
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if current_user.role == "admin":
            return redirect(url_for("job.manage_jobs"))
        return redirect(url_for("student.dashboard"))

    with app.app_context():
        db.create_all()
        _ensure_student_profile_compat_schema()
        _ensure_jobs_compat_schema()
        _ensure_job_applications_compat_schema()
        _ensure_email_queue_compat_schema()

    from utils.email_queue_worker import start_email_queue_worker

    start_email_queue_worker(app)
    return app


AUTO_CREATE_APP = os.getenv("CAREER_GUIDANCE_AUTO_CREATE_APP", "1") == "1"
app = create_app() if AUTO_CREATE_APP else None


if __name__ == "__main__":
    if app is None:
        app = create_app()
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("FLASK_RUN_PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )
