from datetime import date, datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from database.db import db
from models import Notification, User, Venue, VenueBooking
from utils.decorators import role_required
from utils.helpers import check_venue_overlap, create_notification

venue_bp = Blueprint("venue", __name__, url_prefix="/venue")


@venue_bp.route("/dashboard")
@role_required(User.ROLE_VENUE_COORDINATOR)
def dashboard():
    """Venue Coordinator Dashboard."""
    today = date.today()
    venues = Venue.query.order_by(Venue.name).all()
    pending_bookings = (
        VenueBooking.query.filter_by(status=VenueBooking.STATUS_PENDING)
        .order_by(VenueBooking.booking_date.asc(), VenueBooking.start_time.asc())
        .all()
    )
    upcoming_approved = (
        VenueBooking.query.filter(
            VenueBooking.status == VenueBooking.STATUS_APPROVED,
            VenueBooking.booking_date >= today,
        )
        .order_by(VenueBooking.booking_date.asc(), VenueBooking.start_time.asc())
        .limit(8)
        .all()
    )

    stats = {
        "total_venues": len(venues),
        "available_venues": sum(1 for v in venues if v.availability_status == Venue.STATUS_AVAILABLE),
        "maintenance_venues": sum(
            1 for v in venues if v.availability_status != Venue.STATUS_AVAILABLE
        ),
        "pending_requests": len(pending_bookings),
        "approved_upcoming": VenueBooking.query.filter(
            VenueBooking.status == VenueBooking.STATUS_APPROVED,
            VenueBooking.booking_date >= today,
        ).count(),
    }

    return render_template(
        "venue_coordinator/dashboard.html",
        stats=stats,
        venues=venues,
        pending_bookings=pending_bookings,
        upcoming_approved=upcoming_approved,
    )


@venue_bp.route("/manage", methods=["GET", "POST"])
@role_required(User.ROLE_VENUE_COORDINATOR)
def manage_venues():
    """Venue Management Page: list, add, edit, and remove campus venues."""
    if request.method == "POST":
        action = request.form.get("action")

        if action == "create":
            name = request.form.get("name", "").strip()
            location = request.form.get("location", "").strip()
            capacity = request.form.get("capacity", type=int)
            venue_type = request.form.get("venue_type", "").strip()
            availability_status = request.form.get(
                "availability_status", Venue.STATUS_AVAILABLE
            ).strip()
            description = request.form.get("description", "").strip()
            amenities = request.form.get("amenities", "").strip()

            if not name or not location or not venue_type or not capacity or capacity <= 0:
                flash("Please provide valid venue name, location, type, and positive capacity.", "danger")
                return redirect(url_for("venue.manage_venues"))

            if Venue.query.filter(Venue.name.ilike(name)).first():
                flash("A venue with this name already exists.", "warning")
                return redirect(url_for("venue.manage_venues"))

            if availability_status not in Venue.VALID_STATUSES:
                availability_status = Venue.STATUS_AVAILABLE

            db.session.add(
                Venue(
                    name=name,
                    location=location,
                    capacity=capacity,
                    venue_type=venue_type,
                    availability_status=availability_status,
                    description=description,
                    amenities=amenities,
                )
            )
            db.session.commit()
            flash(f"Venue '{name}' added successfully.", "success")
            return redirect(url_for("venue.manage_venues"))

        elif action == "edit":
            venue_id = request.form.get("venue_id", type=int)
            venue = Venue.query.get_or_404(venue_id)
            name = request.form.get("name", "").strip()
            location = request.form.get("location", "").strip()
            capacity = request.form.get("capacity", type=int)
            venue_type = request.form.get("venue_type", "").strip()
            availability_status = request.form.get(
                "availability_status", Venue.STATUS_AVAILABLE
            ).strip()
            description = request.form.get("description", "").strip()
            amenities = request.form.get("amenities", "").strip()

            if not name or not location or not venue_type or not capacity or capacity <= 0:
                flash("Invalid venue details provided.", "danger")
                return redirect(url_for("venue.manage_venues"))

            duplicate = Venue.query.filter(
                Venue.name.ilike(name), Venue.id != venue.id
            ).first()
            if duplicate:
                flash("Another venue already uses that name.", "warning")
                return redirect(url_for("venue.manage_venues"))

            venue.name = name
            venue.location = location
            venue.capacity = capacity
            venue.venue_type = venue_type
            if availability_status in Venue.VALID_STATUSES:
                venue.availability_status = availability_status
            venue.description = description
            venue.amenities = amenities

            db.session.commit()
            flash(f"Venue '{venue.name}' updated successfully.", "success")
            return redirect(url_for("venue.manage_venues"))

        elif action == "delete":
            venue_id = request.form.get("venue_id", type=int)
            venue = Venue.query.get_or_404(venue_id)
            if not venue.is_deletable:
                flash(
                    f"Cannot remove '{venue.name}' because it has active bookings or linked events.",
                    "danger",
                )
                return redirect(url_for("venue.manage_venues"))
            name = venue.name
            db.session.delete(venue)
            db.session.commit()
            flash(f"Venue '{name}' removed.", "info")
            return redirect(url_for("venue.manage_venues"))

    status_filter = request.args.get("status", "all")
    search = request.args.get("q", "").strip()
    query = Venue.query
    if status_filter in Venue.VALID_STATUSES:
        query = query.filter_by(availability_status=status_filter)
    if search:
        query = query.filter(Venue.name.ilike(f"%{search}%"))

    venues = query.order_by(Venue.name).all()
    return render_template(
        "venue_coordinator/venues.html",
        venues=venues,
        venue_types=Venue.VENUE_TYPES,
        statuses=Venue.VALID_STATUSES,
        status_filter=status_filter,
        search=search,
    )


@venue_bp.route("/bookings", methods=["GET", "POST"])
@role_required(User.ROLE_VENUE_COORDINATOR)
def bookings():
    """Review venue booking requests, prevent double-booking, and inspect booking schedules."""
    if request.method == "POST":
        booking_id = request.form.get("booking_id", type=int)
        decision = request.form.get("decision", "").strip()
        remarks = request.form.get("remarks", "").strip()

        booking = VenueBooking.query.get_or_404(booking_id)
        coordinator_profile = current_user.coordinator_profile

        if decision == "approve":
            if booking.venue.availability_status != Venue.STATUS_AVAILABLE:
                flash(
                    f"Cannot approve: '{booking.venue.name}' is currently {booking.venue.availability_status}.",
                    "danger",
                )
                return redirect(url_for("venue.bookings"))

            conflict = check_venue_overlap(
                booking.venue_id,
                booking.booking_date,
                booking.start_time,
                booking.end_time,
                exclude_booking_id=booking.id,
            )
            if conflict:
                flash(
                    f"Double-booking prevented! '{booking.venue.name}' already has an approved booking on "
                    f"{booking.booking_date.strftime('%d %b %Y')} from "
                    f"{conflict.start_time.strftime('%I:%M %p')} to {conflict.end_time.strftime('%I:%M %p')} "
                    f"({conflict.purpose}).",
                    "danger",
                )
                return redirect(url_for("venue.bookings"))

            booking.status = VenueBooking.STATUS_APPROVED
            booking.coordinator_remarks = remarks or "Approved by Venue Coordinator."
            booking.reviewed_by_coordinator_id = (
                coordinator_profile.id if coordinator_profile else None
            )
            booking.reviewed_at = datetime.utcnow()

            if booking.event and not booking.event.venue_id:
                booking.event.venue_id = booking.venue_id

            create_notification(
                user_id=booking.organizer.user_id,
                title=f"Venue Booking Approved: {booking.venue.name}",
                message=(
                    f"Your booking request for '{booking.venue.name}' on "
                    f"{booking.booking_date.strftime('%d %b %Y')} "
                    f"({booking.start_time.strftime('%I:%M %p')} - {booking.end_time.strftime('%I:%M %p')}) "
                    f"has been approved."
                ),
                notification_type=Notification.TYPE_VENUE,
                related_event_id=booking.event_id,
            )
            db.session.commit()
            flash(f"Booking approved for '{booking.venue.name}'.", "success")
            return redirect(url_for("venue.bookings"))

        elif decision == "reject":
            booking.status = VenueBooking.STATUS_REJECTED
            booking.coordinator_remarks = remarks or "Rejected due to scheduling or policy conflict."
            booking.reviewed_by_coordinator_id = (
                coordinator_profile.id if coordinator_profile else None
            )
            booking.reviewed_at = datetime.utcnow()

            create_notification(
                user_id=booking.organizer.user_id,
                title=f"Venue Booking Rejected: {booking.venue.name}",
                message=(
                    f"Your booking request for '{booking.venue.name}' on "
                    f"{booking.booking_date.strftime('%d %b %Y')} was rejected. "
                    f"Remarks: {booking.coordinator_remarks}"
                ),
                notification_type=Notification.TYPE_VENUE,
                related_event_id=booking.event_id,
            )
            db.session.commit()
            flash("Booking request rejected.", "warning")
            return redirect(url_for("venue.bookings"))

    status_filter = request.args.get("status", "all")
    venue_filter = request.args.get("venue_id", type=int)

    query = VenueBooking.query
    if status_filter != "all":
        query = query.filter_by(status=status_filter)
    if venue_filter:
        query = query.filter_by(venue_id=venue_filter)

    all_bookings = query.order_by(
        VenueBooking.booking_date.desc(), VenueBooking.start_time.asc()
    ).all()

    # Precompute conflict flags for pending bookings so coordinator sees warnings immediately
    conflict_ids = set()
    for b in all_bookings:
        if b.status == VenueBooking.STATUS_PENDING and b.has_conflict():
            conflict_ids.add(b.id)

    approved_schedule = (
        VenueBooking.query.filter_by(status=VenueBooking.STATUS_APPROVED)
        .order_by(VenueBooking.booking_date.asc(), VenueBooking.start_time.asc())
        .all()
    )
    venues = Venue.query.order_by(Venue.name).all()

    return render_template(
        "venue_coordinator/bookings.html",
        bookings=all_bookings,
        approved_schedule=approved_schedule,
        venues=venues,
        conflict_ids=conflict_ids,
        status_filter=status_filter,
        venue_filter=venue_filter,
    )
