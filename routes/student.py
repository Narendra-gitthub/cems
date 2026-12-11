from datetime import date, datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import or_
from database.db import db
from models import Event, EventCategory, Notification, Registration, User
from utils.decorators import role_required
from utils.helpers import create_notification

student_bp = Blueprint("student", __name__, url_prefix="/student")


@student_bp.route("/dashboard")
@role_required(User.ROLE_STUDENT)
def dashboard():
    """Student Dashboard with upcoming events, filters, registrations, past events, and notifications."""
    student = current_user.student_profile
    today = date.today()
    search = request.args.get("q", "").strip()
    category_id = request.args.get("category", type=int)

    upcoming_query = Event.query.filter(
        Event.approval_status == Event.STATUS_APPROVED,
        Event.event_date >= today,
    )
    if search:
        pattern = f"%{search}%"
        upcoming_query = upcoming_query.filter(
            or_(Event.title.ilike(pattern), Event.description.ilike(pattern))
        )
    if category_id:
        upcoming_query = upcoming_query.filter(Event.category_id == category_id)

    upcoming_events = upcoming_query.order_by(
        Event.event_date.asc(), Event.start_time.asc()
    ).all()

    past_events = (
        Event.query.filter(
            Event.approval_status == Event.STATUS_APPROVED,
            Event.event_date < today,
        )
        .order_by(Event.event_date.desc())
        .limit(6)
        .all()
    )

    my_registrations = (
        Registration.query.join(Event)
        .filter(Registration.student_id == student.id)
        .order_by(Event.event_date.asc())
        .all()
    )
    reg_map = {r.event_id: r for r in my_registrations}

    active_regs = [r for r in my_registrations if r.status == Registration.STATUS_REGISTERED]
    upcoming_registered_count = sum(1 for r in active_regs if r.event.is_upcoming)
    past_registered_count = sum(1 for r in active_regs if r.event.is_past)

    recent_notifications = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(5)
        .all()
    )
    categories = EventCategory.query.filter_by(is_active=True).order_by(EventCategory.name).all()

    return render_template(
        "student/dashboard.html",
        student=student,
        upcoming_events=upcoming_events,
        past_events=past_events,
        my_registrations=my_registrations,
        reg_map=reg_map,
        categories=categories,
        search=search,
        selected_category=category_id,
        upcoming_registered_count=upcoming_registered_count,
        past_registered_count=past_registered_count,
        recent_notifications=recent_notifications,
    )


@student_bp.route("/registrations")
@role_required(User.ROLE_STUDENT)
def registrations():
    """Student Registration Management Page."""
    student = current_user.student_profile
    status_filter = request.args.get("status", "all")

    query = (
        Registration.query.join(Event)
        .filter(Registration.student_id == student.id)
        .order_by(Event.event_date.desc(), Event.start_time.asc())
    )
    if status_filter in (Registration.STATUS_REGISTERED, Registration.STATUS_CANCELLED):
        query = query.filter(Registration.status == status_filter)

    regs = query.all()
    return render_template(
        "student/registrations.html",
        registrations=regs,
        status_filter=status_filter,
    )


@student_bp.route("/events/<int:event_id>/register", methods=["POST"])
@role_required(User.ROLE_STUDENT)
def register_event(event_id: int):
    """Register the current student for an approved event."""
    student = current_user.student_profile
    event = Event.query.get_or_404(event_id)
    next_url = request.form.get("next") or url_for("main.event_detail", event_id=event.id)

    if event.approval_status != Event.STATUS_APPROVED:
        flash("You cannot register for an unapproved event.", "danger")
        return redirect(next_url)

    if event.is_past:
        flash("Registration is closed because this event has already ended.", "warning")
        return redirect(next_url)

    if datetime.now() > event.registration_deadline:
        flash("The registration deadline for this event has passed.", "warning")
        return redirect(next_url)

    existing = Registration.query.filter_by(
        student_id=student.id, event_id=event.id
    ).first()

    if existing and existing.status == Registration.STATUS_REGISTERED:
        flash("You are already registered for this event.", "info")
        return redirect(next_url)

    if event.registered_count >= event.max_participants:
        flash("Registration failed: this event has reached maximum capacity.", "danger")
        return redirect(next_url)

    if existing and existing.status == Registration.STATUS_CANCELLED:
        existing.status = Registration.STATUS_REGISTERED
        existing.cancelled_at = None
        existing.registration_date = datetime.utcnow()
    else:
        reg = Registration(
            student_id=student.id,
            event_id=event.id,
            status=Registration.STATUS_REGISTERED,
        )
        db.session.add(reg)

    venue_name = event.venue.name if event.venue else "TBA"
    create_notification(
        user_id=current_user.id,
        title=f"Registration Confirmed: {event.title}",
        message=(
            f"You are successfully registered for '{event.title}' on "
            f"{event.event_date.strftime('%d %b %Y')} at {event.start_time.strftime('%I:%M %p')} "
            f"({venue_name})."
        ),
        notification_type=Notification.TYPE_REGISTRATION,
        related_event_id=event.id,
    )
    db.session.commit()
    flash(f"Successfully registered for '{event.title}'!", "success")
    return redirect(next_url)


@student_bp.route("/events/<int:event_id>/cancel", methods=["POST"])
@role_required(User.ROLE_STUDENT)
def cancel_registration(event_id: int):
    """Cancel an active student registration."""
    student = current_user.student_profile
    event = Event.query.get_or_404(event_id)
    next_url = request.form.get("next") or url_for("student.registrations")

    reg = Registration.query.filter_by(
        student_id=student.id,
        event_id=event.id,
        status=Registration.STATUS_REGISTERED,
    ).first()

    if not reg:
        flash("No active registration found for this event.", "warning")
        return redirect(next_url)

    if event.is_past:
        flash("Cannot cancel registration for an event that has already taken place.", "danger")
        return redirect(next_url)

    reg.status = Registration.STATUS_CANCELLED
    reg.cancelled_at = datetime.utcnow()

    create_notification(
        user_id=current_user.id,
        title=f"Registration Cancelled: {event.title}",
        message=(
            f"Your registration for '{event.title}' scheduled on "
            f"{event.event_date.strftime('%d %b %Y')} has been cancelled."
        ),
        notification_type=Notification.TYPE_CANCELLATION,
        related_event_id=event.id,
    )
    db.session.commit()
    flash(f"Registration for '{event.title}' has been cancelled.", "info")
    return redirect(next_url)
