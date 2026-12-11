from datetime import datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import or_
from database.db import db
from models import (
    Administrator,
    Attendance,
    Event,
    EventCategory,
    Notification,
    Organizer,
    Registration,
    Student,
    User,
    VenueBooking,
    VenueCoordinator,
)
from utils.decorators import role_required
from utils.helpers import create_notification

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@role_required(User.ROLE_ADMIN)
def dashboard():
    """Administrator Dashboard with system-wide KPIs and pending approvals."""
    total_users = User.query.count()
    total_students = User.query.filter_by(role=User.ROLE_STUDENT).count()
    total_organizers = User.query.filter_by(role=User.ROLE_ORGANIZER).count()
    total_events = Event.query.count()
    pending_events_count = Event.query.filter_by(approval_status=Event.STATUS_PENDING).count()
    approved_events_count = Event.query.filter_by(approval_status=Event.STATUS_APPROVED).count()
    total_registrations = Registration.query.filter_by(
        status=Registration.STATUS_REGISTERED
    ).count()
    total_present = Attendance.query.filter_by(status=Attendance.STATUS_PRESENT).count()
    total_attendance_marked = Attendance.query.count()
    attendance_rate = (
        round((total_present / total_attendance_marked) * 100, 1)
        if total_attendance_marked > 0
        else 0.0
    )
    pending_venue_bookings = VenueBooking.query.filter_by(
        status=VenueBooking.STATUS_PENDING
    ).count()

    pending_events = (
        Event.query.filter_by(approval_status=Event.STATUS_PENDING)
        .order_by(Event.event_date.asc())
        .limit(6)
        .all()
    )
    recent_events = Event.query.order_by(Event.created_at.desc()).limit(6).all()

    stats = {
        "total_users": total_users,
        "total_students": total_students,
        "total_organizers": total_organizers,
        "total_events": total_events,
        "pending_approvals": pending_events_count,
        "approved_events": approved_events_count,
        "total_registrations": total_registrations,
        "attendance_rate": attendance_rate,
        "pending_venue_bookings": pending_venue_bookings,
    }
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        pending_events=pending_events,
        recent_events=recent_events,
    )


@admin_bp.route("/approvals")
@role_required(User.ROLE_ADMIN)
def approvals():
    """Event Approval Management Page listing submitted events."""
    status_filter = request.args.get("status", Event.STATUS_PENDING)
    query = Event.query
    if status_filter != "all":
        query = query.filter_by(approval_status=status_filter)

    events = query.order_by(Event.event_date.asc(), Event.created_at.desc()).all()
    selected_id = request.args.get("inspect", type=int)
    inspect_event = Event.query.get(selected_id) if selected_id else (events[0] if events else None)

    return render_template(
        "events/approval.html",
        events=events,
        inspect_event=inspect_event,
        status_filter=status_filter,
    )


@admin_bp.route("/approvals/<int:event_id>", methods=["GET", "POST"])
@role_required(User.ROLE_ADMIN)
def review_event(event_id: int):
    """Inspect a specific event and approve or reject it with reason."""
    event = Event.query.get_or_404(event_id)

    if request.method == "POST":
        decision = request.form.get("decision", "").strip()
        rejection_reason = request.form.get("rejection_reason", "").strip()
        admin_profile = current_user.admin_profile

        if decision == "approve":
            event.approval_status = Event.STATUS_APPROVED
            event.rejection_reason = None
            event.reviewed_by_admin_id = admin_profile.id if admin_profile else None
            event.reviewed_at = datetime.utcnow()

            create_notification(
                user_id=event.organizer.user_id,
                title=f"Event Approved: {event.title}",
                message=(
                    f"Congratulations! Your event '{event.title}' scheduled for "
                    f"{event.event_date.strftime('%d %b %Y')} has been approved by "
                    f"{current_user.full_name} and is now publicly visible to students."
                ),
                notification_type=Notification.TYPE_APPROVAL,
                related_event_id=event.id,
            )
            db.session.commit()
            flash(f"Event '{event.title}' has been approved and published.", "success")
            return redirect(url_for("admin.approvals", status=Event.STATUS_PENDING))

        elif decision == "reject":
            if not rejection_reason:
                flash("Please provide a clear rejection reason before rejecting an event.", "danger")
                return redirect(url_for("admin.review_event", event_id=event.id))

            event.approval_status = Event.STATUS_REJECTED
            event.rejection_reason = rejection_reason
            event.reviewed_by_admin_id = admin_profile.id if admin_profile else None
            event.reviewed_at = datetime.utcnow()

            create_notification(
                user_id=event.organizer.user_id,
                title=f"Event Rejected: {event.title}",
                message=(
                    f"Your event '{event.title}' was rejected by {current_user.full_name}. "
                    f"Reason: {rejection_reason}"
                ),
                notification_type=Notification.TYPE_APPROVAL,
                related_event_id=event.id,
            )
            db.session.commit()
            flash(f"Event '{event.title}' has been rejected with feedback.", "warning")
            return redirect(url_for("admin.approvals", status=Event.STATUS_PENDING))

    all_events = Event.query.order_by(Event.created_at.desc()).all()
    return render_template(
        "events/approval.html",
        events=all_events,
        inspect_event=event,
        status_filter=event.approval_status,
    )


@admin_bp.route("/events")
@role_required(User.ROLE_ADMIN)
def all_events():
    """View all campus events across every approval status."""
    status_filter = request.args.get("status", "all")
    search = request.args.get("q", "").strip()
    query = Event.query
    if status_filter != "all":
        query = query.filter_by(approval_status=status_filter)
    if search:
        query = query.filter(Event.title.ilike(f"%{search}%"))

    events = query.order_by(Event.event_date.desc()).all()
    return render_template(
        "admin/events.html",
        events=events,
        status_filter=status_filter,
        search=search,
    )


@admin_bp.route("/users", methods=["GET", "POST"])
@role_required(User.ROLE_ADMIN)
def users():
    """Manage user accounts, activate/deactivate users, or create new accounts."""
    if request.method == "POST":
        action = request.form.get("action")

        if action == "toggle_status":
            user_id = request.form.get("user_id", type=int)
            target_user = User.query.get_or_404(user_id)
            if target_user.id == current_user.id:
                flash("You cannot deactivate your own administrator account.", "danger")
                return redirect(url_for("admin.users"))
            target_user.is_active = not target_user.is_active
            db.session.commit()
            state = "activated" if target_user.is_active else "deactivated"
            flash(f"Account for {target_user.full_name} has been {state}.", "success")
            return redirect(url_for("admin.users"))

        elif action == "create_user":
            full_name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip().lower()
            phone = request.form.get("phone", "").strip()
            role = request.form.get("role", User.ROLE_STUDENT).strip()
            password = request.form.get("password", "").strip()
            department = request.form.get("department", "Computer Science & Engineering").strip()
            identifier = request.form.get("identifier", "").strip().upper()

            if not full_name or not email or len(password) < 6 or role not in User.VALID_ROLES:
                flash("Please fill in valid user details and a password of at least 6 characters.", "danger")
                return redirect(url_for("admin.users"))

            if User.query.filter_by(email=email).first():
                flash("A user with this email already exists.", "danger")
                return redirect(url_for("admin.users"))

            new_user = User(
                full_name=full_name,
                email=email,
                phone=phone,
                role=role,
                is_active=True,
            )
            new_user.set_password(password)
            db.session.add(new_user)
            db.session.flush()

            code = identifier or f"CEMS-{new_user.id:04d}"
            if role == User.ROLE_STUDENT:
                db.session.add(
                    Student(user_id=new_user.id, enrollment_number=code, department=department, semester=1)
                )
            elif role == User.ROLE_ORGANIZER:
                db.session.add(
                    Organizer(user_id=new_user.id, department=department, designation="Coordinator")
                )
            elif role == User.ROLE_ADMIN:
                db.session.add(Administrator(user_id=new_user.id, employee_id=code))
            elif role == User.ROLE_VENUE_COORDINATOR:
                db.session.add(VenueCoordinator(user_id=new_user.id, employee_id=code))

            db.session.commit()
            flash(f"New {new_user.role_label} account created for {full_name}.", "success")
            return redirect(url_for("admin.users"))

    role_filter = request.args.get("role", "all")
    search = request.args.get("q", "").strip()

    query = User.query
    if role_filter in User.VALID_ROLES:
        query = query.filter_by(role=role_filter)
    if search:
        pattern = f"%{search}%"
        query = query.filter(or_(User.full_name.ilike(pattern), User.email.ilike(pattern)))

    user_list = query.order_by(User.created_at.desc()).all()
    return render_template(
        "admin/users.html",
        users=user_list,
        role_filter=role_filter,
        search=search,
    )


@admin_bp.route("/categories", methods=["GET", "POST"])
@role_required(User.ROLE_ADMIN)
def categories():
    """Manage event categories."""
    if request.method == "POST":
        action = request.form.get("action")

        if action == "create":
            name = request.form.get("name", "").strip()
            description = request.form.get("description", "").strip()
            color_badge = request.form.get("color_badge", "primary").strip()
            if not name:
                flash("Category name is required.", "danger")
                return redirect(url_for("admin.categories"))
            if EventCategory.query.filter(EventCategory.name.ilike(name)).first():
                flash("A category with this name already exists.", "warning")
                return redirect(url_for("admin.categories"))
            db.session.add(
                EventCategory(
                    name=name,
                    description=description,
                    color_badge=color_badge,
                    is_active=True,
                )
            )
            db.session.commit()
            flash(f"Category '{name}' created.", "success")
            return redirect(url_for("admin.categories"))

        elif action == "edit":
            cat_id = request.form.get("category_id", type=int)
            cat = EventCategory.query.get_or_404(cat_id)
            name = request.form.get("name", "").strip()
            description = request.form.get("description", "").strip()
            color_badge = request.form.get("color_badge", "primary").strip()
            if name:
                cat.name = name
            cat.description = description
            cat.color_badge = color_badge
            db.session.commit()
            flash(f"Category '{cat.name}' updated.", "success")
            return redirect(url_for("admin.categories"))

        elif action == "toggle":
            cat_id = request.form.get("category_id", type=int)
            cat = EventCategory.query.get_or_404(cat_id)
            cat.is_active = not cat.is_active
            db.session.commit()
            flash(
                f"Category '{cat.name}' marked as {'Active' if cat.is_active else 'Inactive'}.",
                "info",
            )
            return redirect(url_for("admin.categories"))

    all_categories = EventCategory.query.order_by(EventCategory.name).all()
    return render_template("admin/categories.html", categories=all_categories)


@admin_bp.route("/venue-bookings")
@role_required(User.ROLE_ADMIN)
def venue_bookings():
    """Read-only overview of all venue booking requests for Administrator monitoring."""
    status_filter = request.args.get("status", "all")
    query = VenueBooking.query
    if status_filter != "all":
        query = query.filter_by(status=status_filter)
    bookings = query.order_by(VenueBooking.booking_date.desc(), VenueBooking.created_at.desc()).all()
    return render_template(
        "admin/venue_bookings.html",
        bookings=bookings,
        status_filter=status_filter,
    )


@admin_bp.route("/announcements", methods=["POST"])
@role_required(User.ROLE_ADMIN)
def broadcast_announcement():
    """Send an important campus-wide announcement notification."""
    title = request.form.get("title", "").strip()
    message = request.form.get("message", "").strip()
    target_role = request.form.get("target_role", "all")

    if not title or not message:
        flash("Announcement title and message are required.", "danger")
        return redirect(url_for("admin.dashboard"))

    query = User.query.filter_by(is_active=True)
    if target_role in User.VALID_ROLES:
        query = query.filter_by(role=target_role)
    recipients = query.all()

    for user in recipients:
        create_notification(
            user_id=user.id,
            title=f"[Campus Announcement] {title}",
            message=message,
            notification_type=Notification.TYPE_ANNOUNCEMENT,
        )
    db.session.commit()
    flash(f"Announcement broadcast to {len(recipients)} active user(s).", "success")
    return redirect(url_for("admin.dashboard"))
