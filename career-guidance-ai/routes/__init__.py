from functools import wraps

from flask import flash, redirect, url_for
from flask_login import current_user


def role_required(required_role: str):
    """Enforce role-based access for authenticated users."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(*args, **kwargs):
            if not current_user.is_authenticated:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("auth.login"))

            if current_user.role != required_role:
                flash("You are not authorized to access this page.", "danger")
                if current_user.role == "admin":
                    return redirect(url_for("job.manage_jobs"))
                return redirect(url_for("student.dashboard"))

            return view_func(*args, **kwargs)

        return wrapped_view

    return decorator

