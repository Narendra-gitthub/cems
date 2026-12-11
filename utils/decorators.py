from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user, login_required


def role_required(*roles):
    """Ensure the authenticated user is active and holds one of the allowed roles."""

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapped_view(*args, **kwargs):
            if not current_user.is_active:
                flash("Your account has been deactivated. Please contact the administrator.", "danger")
                return redirect(url_for("auth.logout"))
            if current_user.role not in roles:
                abort(403)
            return view_func(*args, **kwargs)

        return wrapped_view

    return decorator
