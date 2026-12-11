from datetime import date, datetime
from flask import Blueprint, current_app, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_
from database.db import db
from models import Event, EventCategory, Registration, User, Venue

main_bp = Blueprint("main", __name__)


@main_bp.route("/media/posters/<path:filename>")
def uploaded_poster(filename: str):
    """Serve uploaded event posters stored in UPLOAD_FOLDER (used on serverless deployments)."""
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename)


@main_bp.route("/")
def index():
    """Public landing homepage showcasing platform features and upcoming approved events."""
    today = date.today()
    upcoming_events = (
        Event.query.filter(
            Event.approval_status == Event.STATUS_APPROVED,
            Event.event_date >= today,
        )
        .order_by(Event.event_date.asc(), Event.start_time.asc())
        .limit(6)
        .all()
    )
    categories = EventCategory.query.filter_by(is_active=True).order_by(EventCategory.name).all()
    stats = {
        "approved_events": Event.query.filter_by(approval_status=Event.STATUS_APPROVED).count(),
        "total_venues": Venue.query.count(),
        "total_students": User.query.filter_by(role=User.ROLE_STUDENT, is_active=True).count(),
        "total_registrations": Registration.query.filter_by(
            status=Registration.STATUS_REGISTERED
        ).count(),
    }
    return render_template(
        "index.html",
        upcoming_events=upcoming_events,
        categories=categories,
        stats=stats,
    )


@main_bp.route("/events")
def events_list():
    """Public Events Listing Page displaying only administrator-approved events."""
    search = request.args.get("q", "").strip()
    category_id = request.args.get("category", type=int)
    timeline = request.args.get("timeline", "upcoming")
    today = date.today()

    query = Event.query.filter(Event.approval_status == Event.STATUS_APPROVED)

    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(Event.title.ilike(pattern), Event.description.ilike(pattern))
        )

    if category_id:
        query = query.filter(Event.category_id == category_id)

    if timeline == "upcoming":
        query = query.filter(Event.event_date >= today).order_by(
            Event.event_date.asc(), Event.start_time.asc()
        )
    elif timeline == "past":
        query = query.filter(Event.event_date < today).order_by(
            Event.event_date.desc(), Event.start_time.desc()
        )
    else:
        query = query.order_by(Event.event_date.desc(), Event.start_time.asc())

    events = query.all()
    categories = EventCategory.query.filter_by(is_active=True).order_by(EventCategory.name).all()

    student_registrations = {}
    if current_user.is_authenticated and current_user.role == User.ROLE_STUDENT and current_user.student_profile:
        regs = Registration.query.filter_by(student_id=current_user.student_profile.id).all()
        student_registrations = {r.event_id: r for r in regs}

    return render_template(
        "events/list.html",
        events=events,
        categories=categories,
        search=search,
        selected_category=category_id,
        timeline=timeline,
        student_registrations=student_registrations,
    )


@main_bp.route("/events/<int:event_id>")
def event_detail(event_id: int):
    """Event Details Page. Unapproved events are hidden from public users."""
    event = Event.query.get_or_404(event_id)

    can_preview_unapproved = False
    if current_user.is_authenticated:
        if current_user.role == User.ROLE_ADMIN:
            can_preview_unapproved = True
        elif (
            current_user.role == User.ROLE_ORGANIZER
            and current_user.organizer_profile
            and event.organizer_id == current_user.organizer_profile.id
        ):
            can_preview_unapproved = True
        elif current_user.role == User.ROLE_VENUE_COORDINATOR:
            can_preview_unapproved = True

    if event.approval_status != Event.STATUS_APPROVED and not can_preview_unapproved:
        flash("This event is not currently published.", "warning")
        return redirect(url_for("main.events_list"))

    existing_registration = None
    if (
        current_user.is_authenticated
        and current_user.role == User.ROLE_STUDENT
        and current_user.student_profile
    ):
        existing_registration = Registration.query.filter_by(
            student_id=current_user.student_profile.id,
            event_id=event.id,
        ).first()

    return render_template(
        "events/detail.html",
        event=event,
        existing_registration=existing_registration,
        now=datetime.now(),
    )


@main_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """User Profile Management page for all four user roles."""
    if request.method == "POST":
        action = request.form.get("action", "update_profile")

        if action == "update_profile":
            full_name = request.form.get("full_name", "").strip()
            phone = request.form.get("phone", "").strip()

            if len(full_name) < 2:
                flash("Full name must be at least 2 characters long.", "danger")
                return redirect(url_for("main.profile"))

            current_user.full_name = full_name
            current_user.phone = phone

            if current_user.role == User.ROLE_STUDENT and current_user.student_profile:
                dept = request.form.get("department", "").strip()
                sem = request.form.get("semester", type=int) or 1
                batch = request.form.get("batch_year", "").strip()
                if dept:
                    current_user.student_profile.department = dept
                if 1 <= sem <= 12:
                    current_user.student_profile.semester = sem
                current_user.student_profile.batch_year = batch

            elif current_user.role == User.ROLE_ORGANIZER and current_user.organizer_profile:
                dept = request.form.get("department", "").strip()
                designation = request.form.get("designation", "").strip()
                club = request.form.get("club_or_society", "").strip()
                if dept:
                    current_user.organizer_profile.department = dept
                if designation:
                    current_user.organizer_profile.designation = designation
                current_user.organizer_profile.club_or_society = club

            elif current_user.role == User.ROLE_ADMIN and current_user.admin_profile:
                office = request.form.get("office_location", "").strip()
                if office:
                    current_user.admin_profile.office_location = office

            elif (
                current_user.role == User.ROLE_VENUE_COORDINATOR
                and current_user.coordinator_profile
            ):
                zone = request.form.get("assigned_zone", "").strip()
                if zone:
                    current_user.coordinator_profile.assigned_zone = zone

            db.session.commit()
            flash("Profile details updated successfully.", "success")
            return redirect(url_for("main.profile"))

        elif action == "change_password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")

            if not current_user.check_password(current_pw):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("main.profile"))
            if len(new_pw) < 6:
                flash("New password must be at least 6 characters long.", "danger")
                return redirect(url_for("main.profile"))
            if new_pw != confirm_pw:
                flash("New password and confirmation do not match.", "danger")
                return redirect(url_for("main.profile"))

            current_user.set_password(new_pw)
            db.session.commit()
            flash("Password updated successfully.", "success")
            return redirect(url_for("main.profile"))

    return render_template("profile.html")
