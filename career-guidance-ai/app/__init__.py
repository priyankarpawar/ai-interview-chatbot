from flask import Flask, flash, redirect, url_for
from sqlalchemy import inspect, text

from config import Config

from .extensions import db, login_manager


def _ensure_legacy_user_schema_compatibility():
    """Backfill older user table schema to match current model fields."""
    inspector = inspect(db.engine)
    if "users" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("users")}
    with db.engine.begin() as connection:
        if "password_hash" not in columns:
            if "password" in columns:
                connection.execute(
                    text("ALTER TABLE users CHANGE COLUMN password password_hash VARCHAR(255) NOT NULL")
                )
            else:
                connection.execute(
                    text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255) NOT NULL DEFAULT ''")
                )

        if "created_at" not in columns:
            connection.execute(
                text(
                    "ALTER TABLE users "
                    "ADD COLUMN created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP"
                )
            )


def _ensure_student_profile_schema():
    inspector = inspect(db.engine)
    if "student_profiles" in inspector.get_table_names():
        return

    with db.engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE student_profiles ("
                "id INT AUTO_INCREMENT PRIMARY KEY, "
                "user_id INT NOT NULL UNIQUE, "
                "highest_education VARCHAR(120) NOT NULL, "
                "institution VARCHAR(180) NOT NULL, "
                "graduation_year INT NOT NULL, "
                "technical_skills TEXT NOT NULL, "
                "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, "
                "updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, "
                "CONSTRAINT fk_student_profiles_user_id "
                "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"
                ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
            )
        )


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)

    from .models import User  # noqa: F401

    with app.app_context():
        _ensure_legacy_user_schema_compatibility()
        _ensure_student_profile_schema()

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @login_manager.unauthorized_handler
    def handle_unauthorized():
        flash("Please log in to access this page.", "warning")
        return redirect(url_for("auth.login"))

    from .routes.auth_routes import auth_bp

    app.register_blueprint(auth_bp)

    @app.errorhandler(403)
    def forbidden(_error):
        return "403 Forbidden", 403

    @app.errorhandler(404)
    def not_found(_error):
        return "404 Not Found", 404

    @app.errorhandler(500)
    def internal_server_error(_error):
        return "500 Internal Server Error", 500

    return app
