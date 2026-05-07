from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import StudentProfile, User

auth_bp = Blueprint("auth", __name__)


def role_required(required_role: str):
    """Restrict access to users with a specific role."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(*args, **kwargs):
            if not current_user.is_authenticated:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("auth.login"))

            if current_user.role != required_role:
                flash("You are not authorized to access this page.", "danger")
                abort(403)

            return view_func(*args, **kwargs)

        return wrapped_view

    return decorator


def _redirect_by_role(user: User):
    if user.role == "admin":
        return redirect(url_for("auth.admin_dashboard"))
    return redirect(url_for("auth.student_dashboard"))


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
            flash("Name, email, and password are required.", "danger")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "danger")
            return render_template("register.html")

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("An account with this email already exists.", "danger")
            return render_template("register.html")

        user = User(name=name, email=email, role="student")
        user.set_password(password)

        try:
            db.session.add(user)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Unable to create account. Please try again.", "danger")
            return render_template("register.html")

        flash("Account created successfully. Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"

        user = User.query.filter_by(email=email).first()

        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")

        login_user(user, remember=remember)
        flash("Login successful.", "success")

        next_page = request.args.get("next")
        if next_page and next_page.startswith("/"):
            return redirect(next_page)
        return _redirect_by_role(user)

    return render_template("login.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/student/dashboard")
@login_required
def student_dashboard():
    if current_user.role == "admin":
        return redirect(url_for("auth.admin_dashboard"))
    return render_template(
        "student_dashboard.html",
        user=current_user,
        profile=current_user.profile,
    )


@auth_bp.route("/student/profile", methods=["GET", "POST"])
@login_required
def student_profile():
    if current_user.role == "admin":
        flash("Admins do not have student profiles.", "warning")
        return redirect(url_for("auth.admin_dashboard"))

    profile = current_user.profile
    if request.method == "POST":
        highest_education = request.form.get("highest_education", "").strip()
        institution = request.form.get("institution", "").strip()
        graduation_year_raw = request.form.get("graduation_year", "").strip()
        technical_skills = request.form.get("technical_skills", "").strip()

        if (
            not highest_education
            or not institution
            or not graduation_year_raw
            or not technical_skills
        ):
            flash("All profile fields are required.", "danger")
            return render_template("student_profile.html", user=current_user, profile=profile)

        try:
            graduation_year = int(graduation_year_raw)
        except ValueError:
            flash("Graduation year must be a valid number.", "danger")
            return render_template("student_profile.html", user=current_user, profile=profile)

        if graduation_year < 1980 or graduation_year > 2100:
            flash("Graduation year must be between 1980 and 2100.", "danger")
            return render_template("student_profile.html", user=current_user, profile=profile)

        if profile is None:
            profile = StudentProfile(
                user_id=current_user.id,
                highest_education=highest_education,
                institution=institution,
                graduation_year=graduation_year,
                technical_skills=technical_skills,
            )
            db.session.add(profile)
        else:
            profile.highest_education = highest_education
            profile.institution = institution
            profile.graduation_year = graduation_year
            profile.technical_skills = technical_skills

        db.session.commit()
        flash("Student profile saved successfully.", "success")
        return redirect(url_for("auth.student_dashboard"))

    return render_template("student_profile.html", user=current_user, profile=profile)


@auth_bp.route("/admin/dashboard")
@login_required
@role_required("admin")
def admin_dashboard():
    return render_template("admin_dashboard.html", user=current_user)
