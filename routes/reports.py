import csv
import io
from collections import defaultdict
from flask import Blueprint, Response, jsonify, render_template
from sqlalchemy import func
from database.db import db
from models import (
    Attendance,
    Event,
    EventCategory,
    Registration,
    User,
    Venue,
    VenueBooking,
)
from utils.decorators import role_required

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")


def _build_analytics_payload() -> dict:
    """Compute all 5 dynamic Chart.js datasets directly from SQLite."""
    # 1. Total events by category
    cat_rows = (
        db.session.query(EventCategory.name, func.count(Event.id))
        .outerjoin(Event, Event.category_id == EventCategory.id)
        .group_by(EventCategory.id, EventCategory.name)
        .order_by(EventCategory.name)
        .all()
    )
    events_by_category = {
        "labels": [row[0] for row in cat_rows],
        "counts": [int(row[1]) for row in cat_rows],
    }

    # 2. Monthly event statistics (grouped by YYYY-MM)
    all_events = Event.query.order_by(Event.event_date.asc()).all()
    monthly_counts = defaultdict(int)
    for ev in all_events:
        month_label = ev.event_date.strftime("%b %Y")
        monthly_counts[month_label] += 1
    monthly_events = {
        "labels": list(monthly_counts.keys()),
        "counts": list(monthly_counts.values()),
    }

    # 3. Student registration statistics (Approved events: registered vs capacity)
    approved_events = (
        Event.query.filter_by(approval_status=Event.STATUS_APPROVED)
        .order_by(Event.event_date.asc())
        .all()
    )
    reg_labels = []
    reg_counts = []
    reg_capacities = []
    for ev in approved_events[:10]:
        short_title = ev.title if len(ev.title) <= 24 else ev.title[:22] + ".."
        reg_labels.append(short_title)
        reg_counts.append(ev.registered_count)
        reg_capacities.append(ev.max_participants)
    registration_stats = {
        "labels": reg_labels,
        "registered": reg_counts,
        "capacity": reg_capacities,
    }

    # 4. Event attendance statistics (Present vs Absent per event)
    att_labels = []
    att_present = []
    att_absent = []
    for ev in approved_events:
        stats = ev.attendance_stats
        if stats["present"] > 0 or stats["absent"] > 0:
            short_title = ev.title if len(ev.title) <= 24 else ev.title[:22] + ".."
            att_labels.append(short_title)
            att_present.append(stats["present"])
            att_absent.append(stats["absent"])
    attendance_stats = {
        "labels": att_labels,
        "present": att_present,
        "absent": att_absent,
    }

    # 5. Venue utilization statistics (Approved bookings count per venue)
    venue_rows = (
        db.session.query(Venue.name, func.count(VenueBooking.id))
        .outerjoin(
            VenueBooking,
            (VenueBooking.venue_id == Venue.id)
            & (VenueBooking.status == VenueBooking.STATUS_APPROVED),
        )
        .group_by(Venue.id, Venue.name)
        .order_by(Venue.name)
        .all()
    )
    venue_utilization = {
        "labels": [row[0] for row in venue_rows],
        "counts": [int(row[1]) for row in venue_rows],
    }

    return {
        "events_by_category": events_by_category,
        "monthly_events": monthly_events,
        "registration_stats": registration_stats,
        "attendance_stats": attendance_stats,
        "venue_utilization": venue_utilization,
    }


@reports_bp.route("/")
@role_required(User.ROLE_ADMIN, User.ROLE_ORGANIZER, User.ROLE_VENUE_COORDINATOR)
def index():
    """Reports and Analytics Page with dynamic Chart.js dashboards."""
    total_events = Event.query.count()
    approved_events = Event.query.filter_by(approval_status=Event.STATUS_APPROVED).count()
    total_registrations = Registration.query.filter_by(
        status=Registration.STATUS_REGISTERED
    ).count()
    total_present = Attendance.query.filter_by(status=Attendance.STATUS_PRESENT).count()
    total_att = Attendance.query.count()
    overall_att_rate = round((total_present / total_att) * 100, 1) if total_att > 0 else 0.0
    approved_bookings = VenueBooking.query.filter_by(
        status=VenueBooking.STATUS_APPROVED
    ).count()

    events_summary = Event.query.order_by(Event.event_date.desc()).all()
    analytics_data = _build_analytics_payload()

    summary = {
        "total_events": total_events,
        "approved_events": approved_events,
        "total_registrations": total_registrations,
        "overall_attendance_rate": overall_att_rate,
        "approved_bookings": approved_bookings,
    }
    return render_template(
        "reports/index.html",
        summary=summary,
        events_summary=events_summary,
        analytics_data=analytics_data,
    )


@reports_bp.route("/api/summary")
@role_required(User.ROLE_ADMIN, User.ROLE_ORGANIZER, User.ROLE_VENUE_COORDINATOR)
def api_summary():
    """JSON endpoint providing live Chart.js analytics datasets."""
    return jsonify(_build_analytics_payload())


@reports_bp.route("/export/events.csv")
@role_required(User.ROLE_ADMIN, User.ROLE_ORGANIZER, User.ROLE_VENUE_COORDINATOR)
def export_events_csv():
    """Export complete campus event report as CSV."""
    events = Event.query.order_by(Event.event_date.desc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Event ID",
            "Title",
            "Category",
            "Organizer",
            "Venue",
            "Date",
            "Time",
            "Approval Status",
            "Registered",
            "Max Capacity",
            "Present",
            "Attendance Rate (%)",
        ]
    )
    for ev in events:
        att = ev.attendance_stats
        writer.writerow(
            [
                ev.id,
                ev.title,
                ev.category.name,
                ev.organizer.user.full_name,
                ev.venue.name if ev.venue else "TBA",
                ev.event_date.strftime("%Y-%m-%d"),
                f"{ev.start_time.strftime('%H:%M')} - {ev.end_time.strftime('%H:%M')}",
                ev.approval_status,
                ev.registered_count,
                ev.max_participants,
                att["present"],
                f"{att['percentage']}%",
            ]
        )

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=cems_events_report.csv"},
    )
