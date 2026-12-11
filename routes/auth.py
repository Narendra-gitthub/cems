from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from database.db import db
from models import Organizer, Student, User, VenueCoordinator

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate user and redirect to role-specific dashboard."""
    if current_user.is_authenticated:
        return redirect(url_for(current_user.dashboard_endpoint))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        if not email or not password:
            flash("Please provide both email address and password.", "danger")
            return render_template("auth/login.html")

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email address or password.", "danger")
            return render_template("auth/login.html")

        if not user.is_active:
            flash(
                "Your account is currently deactivated. Please contact the system administrator.",
                "danger",
            )
            return render_template("auth/login.html")

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.full_name}!", "success")

        next_page = request.args.get("next")
        if next_page and next_page.startswith("/"):
            return redirect(next_page)
        return redirect(url_for(user.dashboard_endpoint))

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new Student, Event Organizer, or Venue Coordinator account."""
    if current_user.is_authenticated:
        return redirect(url_for(current_user.dashboard_endpoint))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        role = request.form.get("role", User.ROLE_STUDENT).strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        allowed_self_roles = {
            User.ROLE_STUDENT,
            User.ROLE_ORGANIZER,
            User.ROLE_VENUE_COORDINATOR,
        }
        if role not in allowed_self_roles:
            flash("Invalid role selected for registration.", "danger")
            return render_template("auth/register.html")

        if len(full_name) < 2 or not email or "@" not in email:
            flash("Please provide a valid full name and institutional email address.", "danger")
            return render_template("auth/register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("auth/register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html")

        if User.query.filter_by(email=email).first():
            flash("An account with this email address already exists.", "danger")
            return render_template("auth/register.html")

        if role == User.ROLE_STUDENT:
            enrollment = request.form.get("enrollment_number", "").strip().upper()
            department = request.form.get("department", "").strip()
            semester = request.form.get("semester", type=int) or 1
            batch_year = request.form.get("batch_year", "").strip() or "2024-2028"
            if not enrollment or not department:
                flash("Enrollment number and department are required for students.", "danger")
                return render_template("auth/register.html")
            if Student.query.filter_by(enrollment_number=enrollment).first():
                flash("This enrollment number is already registered.", "danger")
                return render_template("auth/register.html")

        elif role == User.ROLE_ORGANIZER:
            org_department = request.form.get("org_department", "").strip()
            designation = request.form.get("designation", "").strip() or "Event Coordinator"
            club = request.form.get("club_or_society", "").strip()
            if not org_department:
                flash("Department is required for event organizers.", "danger")
                return render_template("auth/register.html")

        elif role == User.ROLE_VENUE_COORDINATOR:
            emp_id = request.form.get("employee_id", "").strip().upper()
            assigned_zone = request.form.get("assigned_zone", "").strip() or "Main Campus"
            if not emp_id:
                flash("Employee ID is required for venue coordinators.", "danger")
                return render_template("auth/register.html")
            if VenueCoordinator.query.filter_by(employee_id=emp_id).first():
                flash("This Employee ID is already registered.", "danger")
                return render_template("auth/register.html")

        user = User(
            full_name=full_name,
            email=email,
            phone=phone,
            role=role,
            is_active=True,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        if role == User.ROLE_STUDENT:
            db.session.add(
                Student(
                    user_id=user.id,
                    enrollment_number=enrollment,
                    department=department,
                    semester=max(1, min(12, semester)),
                    batch_year=batch_year,
                )
            )
        elif role == User.ROLE_ORGANIZER:
            db.session.add(
                Organizer(
                    user_id=user.id,
                    department=org_department,
                    designation=designation,
                    club_or_society=club,
                )
            )
        elif role == User.ROLE_VENUE_COORDINATOR:
            db.session.add(
                VenueCoordinator(
                    user_id=user.id,
                    employee_id=emp_id,
                    assigned_zone=assigned_zone,
                )
            )

        db.session.commit()
        flash("Registration successful! You can now sign in with your credentials.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/logout")
@login_required
def logout():
    """Log out the current user."""
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("main.index"))
