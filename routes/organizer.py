import csv
import io
from datetime import datetime
from typing import Optional
from flask import Blueprint, Response, flash, redirect, render_template, request, url_for
from flask_login import current_user
from database.db import db
from models import (
    Attendance,
    Event,
    EventCategory,
    Notification,
    Registration,
    User,
    Venue,
    VenueBooking,
)
from utils.decorators import role_required
from utils.helpers import (
    check_venue_overlap,
    create_notification,
    get_default_poster_for_category,
    notify_admins,
    notify_venue_coordinators,
    parse_date,
    parse_datetime_local,
    parse_time,
    save_event_poster,
)

organizer_bp = Blueprint("organizer", __name__, url_prefix="/organizer")


def _get_owned_event_or_404(event_id: int) -> Event:
    event = Event.query.get_or_404(event_id)
    if event.organizer_id != current_user.organizer_profile.id:
        from flask import abort
        abort(403)
    return event


@organizer_bp.route("/dashboard")
@role_required(User.ROLE_ORGANIZER)
def dashboard():
    """Event Organizer Dashboard."""
    organizer = current_user.organizer_profile
    status_filter = request.args.get("status", "all")

    query = Event.query.filter_by(organizer_id=organizer.id)
    if status_filter in (
        Event.STATUS_DRAFT,
        Event.STATUS_PENDING,
        Event.STATUS_APPROVED,
        Event.STATUS_REJECTED,
    ):
        query = query.filter_by(approval_status=status_filter)

    my_events = query.order_by(Event.event_date.desc(), Event.created_at.desc()).all()
    all_events = Event.query.filter_by(organizer_id=organizer.id).all()

    total_registrations = sum(e.registered_count for e in all_events)
    stats = {
        "total_events": len(all_events),
        "approved": sum(1 for e in all_events if e.approval_status == Event.STATUS_APPROVED),
        "pending": sum(1 for e in all_events if e.approval_status == Event.STATUS_PENDING),
        "rejected": sum(1 for e in all_events if e.approval_status == Event.STATUS_REJECTED),
        "total_registrations": total_registrations,
    }

    bookings = (
        VenueBooking.query.filter_by(organizer_id=organizer.id)
        .order_by(VenueBooking.created_at.desc())
        .limit(5)
        .all()
    )
    notifications = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(5)
        .all()
    )

    return render_template(
        "organizer/dashboard.html",
        organizer=organizer,
        events=my_events,
        stats=stats,
        status_filter=status_filter,
        bookings=bookings,
        notifications=notifications,
    )


@organizer_bp.route("/events/create", methods=["GET", "POST"])
@role_required(User.ROLE_ORGANIZER)
def create_event():
    """Create Event Page with all 10 required fields."""
    organizer = current_user.organizer_profile
    categories = EventCategory.query.filter_by(is_active=True).order_by(EventCategory.name).all()
    venues = Venue.query.order_by(Venue.name).all()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category_id = request.form.get("category_id", type=int)
        venue_id = request.form.get("venue_id", type=int)
        event_date_str = request.form.get("event_date", "").strip()
        start_time_str = request.form.get("start_time", "").strip()
        end_time_str = request.form.get("end_time", "").strip()
        max_participants = request.form.get("max_participants", type=int)
        deadline_str = request.form.get("registration_deadline", "").strip()
        submit_action = request.form.get("submit_action", "submit")

        if not all([title, description, category_id, event_date_str, start_time_str, end_time_str, deadline_str]):
            flash("Please fill in all required event fields.", "danger")
            return render_template("events/create.html", categories=categories, venues=venues)

        if not max_participants or max_participants <= 0:
            flash("Maximum participants must be a positive number.", "danger")
            return render_template("events/create.html", categories=categories, venues=venues)

        try:
            event_date = parse_date(event_date_str)
            start_time = parse_time(start_time_str)
            end_time = parse_time(end_time_str)
            reg_deadline = parse_datetime_local(deadline_str)
        except ValueError:
            flash("Invalid date or time format provided.", "danger")
            return render_template("events/create.html", categories=categories, venues=venues)

        if end_time <= start_time:
            flash("End time must be later than start time.", "danger")
            return render_template("events/create.html", categories=categories, venues=venues)

        if reg_deadline > datetime.combine(event_date, end_time):
            flash("Registration deadline cannot be after the event ends.", "danger")
            return render_template("events/create.html", categories=categories, venues=venues)

        category = EventCategory.query.get(category_id)
        if not category:
            flash("Selected category does not exist.", "danger")
            return render_template("events/create.html", categories=categories, venues=venues)

        poster_path = get_default_poster_for_category(category.name)
        poster_file = request.files.get("poster_image")
        if poster_file and poster_file.filename:
            try:
                uploaded = save_event_poster(poster_file)
                if uploaded:
                    poster_path = uploaded
            except ValueError as err:
                flash(str(err), "danger")
                return render_template("events/create.html", categories=categories, venues=venues)

        initial_status = (
            Event.STATUS_PENDING if submit_action == "submit" else Event.STATUS_DRAFT
        )
        event = Event(
            title=title,
            description=description,
            category_id=category.id,
            organizer_id=organizer.id,
            venue_id=venue_id if venue_id else None,
            event_date=event_date,
            start_time=start_time,
            end_time=end_time,
            max_participants=max_participants,
            registration_deadline=reg_deadline,
            poster_image=poster_path,
            approval_status=initial_status,
        )
        db.session.add(event)
        db.session.flush()

        if initial_status == Event.STATUS_PENDING:
            notify_admins(
                title=f"New Event Approval Request: {event.title}",
                message=(
                    f"{current_user.full_name} submitted '{event.title}' scheduled for "
                    f"{event.event_date.strftime('%d %b %Y')} for administrative review."
                ),
                notification_type=Notification.TYPE_APPROVAL,
                related_event_id=event.id,
            )

        db.session.commit()
        if initial_status == Event.STATUS_PENDING:
            flash("Event created and submitted for administrator approval!", "success")
        else:
            flash("Event saved as draft. Submit it for approval when ready.", "info")
        return redirect(url_for("organizer.dashboard"))

    return render_template("events/create.html", categories=categories, venues=venues)


@organizer_bp.route("/events/<int:event_id>/edit", methods=["GET", "POST"])
@role_required(User.ROLE_ORGANIZER)
def edit_event(event_id: int):
    """Edit an existing event and notify registered students on schedule/venue updates."""
    event = _get_owned_event_or_404(event_id)
    categories = EventCategory.query.filter_by(is_active=True).order_by(EventCategory.name).all()
    venues = Venue.query.order_by(Venue.name).all()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category_id = request.form.get("category_id", type=int)
        venue_id = request.form.get("venue_id", type=int)
        event_date_str = request.form.get("event_date", "").strip()
        start_time_str = request.form.get("start_time", "").strip()
        end_time_str = request.form.get("end_time", "").strip()
        max_participants = request.form.get("max_participants", type=int)
        deadline_str = request.form.get("registration_deadline", "").strip()

        if not all([title, description, category_id, event_date_str, start_time_str, end_time_str, deadline_str]):
            flash("Please complete all required fields.", "danger")
            return render_template("events/edit.html", event=event, categories=categories, venues=venues)

        if not max_participants or max_participants < event.registered_count:
            flash(
                f"Maximum participants cannot be less than current registrations ({event.registered_count}).",
                "danger",
            )
            return render_template("events/edit.html", event=event, categories=categories, venues=venues)

        try:
            new_date = parse_date(event_date_str)
            new_start = parse_time(start_time_str)
            new_end = parse_time(end_time_str)
            new_deadline = parse_datetime_local(deadline_str)
        except ValueError:
            flash("Invalid date or time format.", "danger")
            return render_template("events/edit.html", event=event, categories=categories, venues=venues)

        if new_end <= new_start:
            flash("End time must be after start time.", "danger")
            return render_template("events/edit.html", event=event, categories=categories, venues=venues)

        poster_file = request.files.get("poster_image")
        if poster_file and poster_file.filename:
            try:
                uploaded = save_event_poster(poster_file)
                if uploaded:
                    event.poster_image = uploaded
            except ValueError as err:
                flash(str(err), "danger")
                return render_template("events/edit.html", event=event, categories=categories, venues=venues)

        schedule_or_venue_changed = (
            event.event_date != new_date
            or event.start_time != new_start
            or event.end_time != new_end
            or event.venue_id != (venue_id if venue_id else None)
        )

        event.title = title
        event.description = description
        event.category_id = category_id
        event.venue_id = venue_id if venue_id else None
        event.event_date = new_date
        event.start_time = new_start
        event.end_time = new_end
        event.max_participants = max_participants
        event.registration_deadline = new_deadline

        if request.form.get("submit_for_approval") == "1" and event.approval_status in (
            Event.STATUS_DRAFT,
            Event.STATUS_REJECTED,
        ):
            event.approval_status = Event.STATUS_PENDING
            event.rejection_reason = None
            notify_admins(
                title=f"Event Resubmitted for Approval: {event.title}",
                message=f"{current_user.full_name} updated and submitted '{event.title}' for review.",
                notification_type=Notification.TYPE_APPROVAL,
                related_event_id=event.id,
            )

        if schedule_or_venue_changed and event.approval_status == Event.STATUS_APPROVED:
            venue_label = event.venue.name if event.venue else "TBA"
            active_regs = Registration.query.filter_by(
                event_id=event.id, status=Registration.STATUS_REGISTERED
            ).all()
            for reg in active_regs:
                create_notification(
                    user_id=reg.student.user_id,
                    title=f"Event Schedule/Venue Updated: {event.title}",
                    message=(
                        f"Important update: '{event.title}' is now scheduled for "
                        f"{event.event_date.strftime('%d %b %Y')} "
                        f"({event.start_time.strftime('%I:%M %p')} - {event.end_time.strftime('%I:%M %p')}) "
                        f"at {venue_label}."
                    ),
                    notification_type=Notification.TYPE_EVENT_UPDATE,
                    related_event_id=event.id,
                )

        db.session.commit()
        flash("Event updated successfully.", "success")
        return redirect(url_for("organizer.dashboard"))

    return render_template("events/edit.html", event=event, categories=categories, venues=venues)


@organizer_bp.route("/events/<int:event_id>/submit", methods=["POST"])
@role_required(User.ROLE_ORGANIZER)
def submit_event(event_id: int):
    """Submit a Draft or Rejected event for administrator approval."""
    event = _get_owned_event_or_404(event_id)
    if event.approval_status not in (Event.STATUS_DRAFT, Event.STATUS_REJECTED):
        flash("Only draft or rejected events can be submitted for approval.", "warning")
        return redirect(url_for("organizer.dashboard"))

    event.approval_status = Event.STATUS_PENDING
    event.rejection_reason = None
    notify_admins(
        title=f"Event Approval Requested: {event.title}",
        message=f"{current_user.full_name} submitted '{event.title}' for administrative approval.",
        notification_type=Notification.TYPE_APPROVAL,
        related_event_id=event.id,
    )
    db.session.commit()
    flash(f"'{event.title}' has been submitted for administrator approval.", "success")
    return redirect(url_for("organizer.dashboard"))


@organizer_bp.route("/events/<int:event_id>/delete", methods=["POST"])
@role_required(User.ROLE_ORGANIZER)
def delete_event(event_id: int):
    """Delete an event if it is eligible for deletion."""
    event = _get_owned_event_or_404(event_id)
    if not event.is_deletable:
        flash(
            "This event cannot be deleted because it is approved and already has registered students or has passed.",
            "danger",
        )
        return redirect(url_for("organizer.dashboard"))

    title = event.title
    db.session.delete(event)
    db.session.commit()
    flash(f"Event '{title}' deleted successfully.", "info")
    return redirect(url_for("organizer.dashboard"))


@organizer_bp.route("/registrations")
@organizer_bp.route("/events/<int:event_id>/registrations")
@role_required(User.ROLE_ORGANIZER)
def registrations(event_id: Optional[int] = None):
    """Registration Management Page for Organizers."""
    organizer = current_user.organizer_profile
    my_events = (
        Event.query.filter_by(organizer_id=organizer.id)
        .order_by(Event.event_date.desc())
        .all()
    )

    selected_event = None
    if event_id is not None:
        selected_event = _get_owned_event_or_404(event_id)
    elif request.args.get("event_id", type=int):
        selected_event = _get_owned_event_or_404(request.args.get("event_id", type=int))
    elif my_events:
        selected_event = my_events[0]

    regs = []
    if selected_event:
        regs = (
            Registration.query.filter_by(event_id=selected_event.id)
            .order_by(Registration.registration_date.desc())
            .all()
        )

    return render_template(
        "organizer/registrations.html",
        events=my_events,
        selected_event=selected_event,
        registrations=regs,
    )


@organizer_bp.route("/events/<int:event_id>/registrations/export")
@role_required(User.ROLE_ORGANIZER)
def export_registrations_csv(event_id: int):
    """Export registered students for an event to CSV."""
    event = _get_owned_event_or_404(event_id)
    regs = (
        Registration.query.filter_by(
            event_id=event.id, status=Registration.STATUS_REGISTERED
        )
        .order_by(Registration.registration_date.asc())
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["Enrollment No", "Student Name", "Email", "Department", "Semester", "Registered At", "Status"]
    )
    for r in regs:
        writer.writerow(
            [
                r.student.enrollment_number,
                r.student.user.full_name,
                r.student.user.email,
                r.student.department,
                r.student.semester,
                r.registration_date.strftime("%Y-%m-%d %H:%M"),
                r.status,
            ]
        )

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=registrations_event_{event.id}.csv"
        },
    )


@organizer_bp.route("/attendance", methods=["GET"])
@organizer_bp.route("/events/<int:event_id>/attendance", methods=["GET", "POST"])
@role_required(User.ROLE_ORGANIZER)
def attendance(event_id: Optional[int] = None):
    """Attendance Management Page for Organizers."""
    organizer = current_user.organizer_profile
    my_events = (
        Event.query.filter_by(
            organizer_id=organizer.id, approval_status=Event.STATUS_APPROVED
        )
        .order_by(Event.event_date.desc())
        .all()
    )

    selected_event = None
    if event_id is not None:
        selected_event = _get_owned_event_or_404(event_id)
    elif request.args.get("event_id", type=int):
        selected_event = _get_owned_event_or_404(request.args.get("event_id", type=int))
    elif my_events:
        selected_event = my_events[0]

    if request.method == "POST" and selected_event:
        active_regs = Registration.query.filter_by(
            event_id=selected_event.id, status=Registration.STATUS_REGISTERED
        ).all()
        updated = 0
        for reg in active_regs:
            status_val = request.form.get(f"status_{reg.id}", Attendance.STATUS_ABSENT)
            if status_val not in (Attendance.STATUS_PRESENT, Attendance.STATUS_ABSENT):
                status_val = Attendance.STATUS_ABSENT
            remarks_val = request.form.get(f"remarks_{reg.id}", "").strip()

            att = Attendance.query.filter_by(registration_id=reg.id).first()
            if att:
                att.status = status_val
                att.remarks = remarks_val
                att.marked_by_organizer_id = organizer.id
                att.marked_at = datetime.utcnow()
            else:
                att = Attendance(
                    registration_id=reg.id,
                    event_id=selected_event.id,
                    student_id=reg.student_id,
                    marked_by_organizer_id=organizer.id,
                    status=status_val,
                    remarks=remarks_val,
                )
                db.session.add(att)
            updated += 1

        db.session.commit()
        flash(f"Attendance saved for {updated} registered participant(s).", "success")
        return redirect(url_for("organizer.attendance", event_id=selected_event.id))

    active_regs = []
    stats = {"total_registered": 0, "present": 0, "absent": 0, "percentage": 0.0}
    if selected_event:
        active_regs = (
            Registration.query.filter_by(
                event_id=selected_event.id, status=Registration.STATUS_REGISTERED
            )
            .order_by(Registration.registration_date.asc())
            .all()
        )
        stats = selected_event.attendance_stats

    return render_template(
        "organizer/attendance.html",
        events=my_events,
        selected_event=selected_event,
        registrations=active_regs,
        stats=stats,
    )


@organizer_bp.route("/events/<int:event_id>/attendance/export")
@role_required(User.ROLE_ORGANIZER)
def export_attendance_csv(event_id: int):
    """Export attendance report for an event as CSV."""
    event = _get_owned_event_or_404(event_id)
    active_regs = (
        Registration.query.filter_by(
            event_id=event.id, status=Registration.STATUS_REGISTERED
        )
        .order_by(Registration.registration_date.asc())
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["Event", "Date", "Enrollment No", "Student Name", "Department", "Attendance Status", "Remarks"]
    )
    for r in active_regs:
        att_status = r.attendance.status if r.attendance else "Not Marked"
        remarks = r.attendance.remarks if r.attendance and r.attendance.remarks else ""
        writer.writerow(
            [
                event.title,
                event.event_date.strftime("%Y-%m-%d"),
                r.student.enrollment_number,
                r.student.user.full_name,
                r.student.department,
                att_status,
                remarks,
            ]
        )

    stats = event.attendance_stats
    writer.writerow([])
    writer.writerow(["Total Registered", stats["total_registered"]])
    writer.writerow(["Present", stats["present"]])
    writer.writerow(["Absent", stats["absent"]])
    writer.writerow(["Attendance Rate (%)", f"{stats['percentage']}%"])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=attendance_report_event_{event.id}.csv"
        },
    )


@organizer_bp.route("/venue-bookings", methods=["GET", "POST"])
@role_required(User.ROLE_ORGANIZER)
def venue_bookings():
    """Request venue bookings and track booking approval status."""
    organizer = current_user.organizer_profile
    venues = Venue.query.order_by(Venue.name).all()
    my_events = Event.query.filter_by(organizer_id=organizer.id).order_by(Event.event_date.desc()).all()

    if request.method == "POST":
        venue_id = request.form.get("venue_id", type=int)
        event_id = request.form.get("event_id", type=int)
        booking_date_str = request.form.get("booking_date", "").strip()
        start_time_str = request.form.get("start_time", "").strip()
        end_time_str = request.form.get("end_time", "").strip()
        purpose = request.form.get("purpose", "").strip()
        expected_attendees = request.form.get("expected_attendees", type=int) or 50

        if not all([venue_id, booking_date_str, start_time_str, end_time_str, purpose]):
            flash("Please complete all required venue booking fields.", "danger")
            return redirect(url_for("organizer.venue_bookings"))

        venue = Venue.query.get_or_404(venue_id)
        if venue.availability_status != Venue.STATUS_AVAILABLE:
            flash(
                f"Venue '{venue.name}' is currently marked as {venue.availability_status} and cannot be booked.",
                "danger",
            )
            return redirect(url_for("organizer.venue_bookings"))

        if expected_attendees <= 0 or expected_attendees > venue.capacity:
            flash(
                f"Expected attendees ({expected_attendees}) must be between 1 and venue capacity ({venue.capacity}).",
                "danger",
            )
            return redirect(url_for("organizer.venue_bookings"))

        try:
            b_date = parse_date(booking_date_str)
            s_time = parse_time(start_time_str)
            e_time = parse_time(end_time_str)
        except ValueError:
            flash("Invalid booking date or time.", "danger")
            return redirect(url_for("organizer.venue_bookings"))

        if e_time <= s_time:
            flash("End time must be later than start time.", "danger")
            return redirect(url_for("organizer.venue_bookings"))

        conflict = check_venue_overlap(venue.id, b_date, s_time, e_time)
        if conflict:
            flash(
                f"Time slot conflict: '{venue.name}' is already booked on {b_date.strftime('%d %b %Y')} "
                f"from {conflict.start_time.strftime('%I:%M %p')} to {conflict.end_time.strftime('%I:%M %p')}.",
                "danger",
            )
            return redirect(url_for("organizer.venue_bookings"))

        booking = VenueBooking(
            venue_id=venue.id,
            event_id=event_id if event_id else None,
            organizer_id=organizer.id,
            booking_date=b_date,
            start_time=s_time,
            end_time=e_time,
            purpose=purpose,
            expected_attendees=expected_attendees,
            status=VenueBooking.STATUS_PENDING,
        )
        db.session.add(booking)
        notify_venue_coordinators(
            title=f"New Venue Booking Request: {venue.name}",
            message=(
                f"{current_user.full_name} requested '{venue.name}' for {b_date.strftime('%d %b %Y')} "
                f"({s_time.strftime('%I:%M %p')} - {e_time.strftime('%I:%M %p')})."
            ),
            notification_type=Notification.TYPE_VENUE,
            related_event_id=event_id if event_id else None,
        )
        db.session.commit()
        flash("Venue booking request submitted to the Venue Coordinator!", "success")
        return redirect(url_for("organizer.venue_bookings"))

    my_bookings = (
        VenueBooking.query.filter_by(organizer_id=organizer.id)
        .order_by(VenueBooking.booking_date.desc(), VenueBooking.created_at.desc())
        .all()
    )
    return render_template(
        "organizer/venue_booking.html",
        venues=venues,
        events=my_events,
        bookings=my_bookings,
    )


@organizer_bp.route("/venue-bookings/<int:booking_id>/cancel", methods=["POST"])
@role_required(User.ROLE_ORGANIZER)
def cancel_venue_booking(booking_id: int):
    """Allow an organizer to cancel their own pending/future venue booking."""
    booking = VenueBooking.query.get_or_404(booking_id)
    if booking.organizer_id != current_user.organizer_profile.id:
        from flask import abort
        abort(403)
    if booking.status not in (VenueBooking.STATUS_PENDING, VenueBooking.STATUS_APPROVED):
        flash("Only pending or approved bookings can be cancelled.", "warning")
        return redirect(url_for("organizer.venue_bookings"))

    booking.status = VenueBooking.STATUS_CANCELLED
    db.session.commit()
    flash("Venue booking cancelled.", "info")
    return redirect(url_for("organizer.venue_bookings"))


@organizer_bp.route("/events/<int:event_id>/announce", methods=["POST"])
@role_required(User.ROLE_ORGANIZER)
def send_announcement(event_id: int):
    """Send an important announcement notification to all registered students of an event."""
    event = _get_owned_event_or_404(event_id)
    title = request.form.get("title", "").strip()
    message = request.form.get("message", "").strip()

    if not title or not message:
        flash("Announcement title and message are required.", "danger")
        return redirect(url_for("organizer.registrations", event_id=event.id))

    active_regs = Registration.query.filter_by(
        event_id=event.id, status=Registration.STATUS_REGISTERED
    ).all()
    for reg in active_regs:
        create_notification(
            user_id=reg.student.user_id,
            title=f"[{event.title}] {title}",
            message=message,
            notification_type=Notification.TYPE_ANNOUNCEMENT,
            related_event_id=event.id,
        )
    db.session.commit()
    flash(f"Announcement sent to {len(active_regs)} registered student(s).", "success")
    return redirect(url_for("organizer.registrations", event_id=event.id))
