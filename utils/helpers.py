import base64
import mimetypes
import os
import secrets
import uuid
from datetime import datetime
from typing import Optional
from flask import current_app, session, request, abort
from werkzeug.utils import secure_filename
from database.db import db
from models import Notification, User, VenueBooking


def generate_csrf_token() -> str:
    """Generate or return the current session's CSRF token."""
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return session["_csrf_token"]


def validate_csrf_token() -> None:
    """Validate CSRF token on state-changing HTTP requests."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        session_token = session.get("_csrf_token")
        submitted_token = (
            request.form.get("csrf_token")
            or request.headers.get("X-CSRFToken")
            or (request.get_json(silent=True) or {}).get("csrf_token")
        )
        if not session_token or not submitted_token or not secrets.compare_digest(
            str(session_token), str(submitted_token)
        ):
            abort(400, description="Invalid or missing CSRF token. Please refresh and try again.")


def allowed_image_file(filename: str) -> bool:
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_IMAGE_EXTENSIONS"]


def get_default_poster_for_category(category_name: str) -> str:
    """Return a suitable built-in SVG poster path based on category name."""
    name = (category_name or "").lower()
    if any(k in name for k in ("tech", "hack", "code", "ai", "compute", "cyber")):
        return "images/posters/tech-symposium.svg"
    if any(k in name for k in ("cultur", "art", "music", "fest", "drama")):
        return "images/posters/cultural-fest.svg"
    if any(k in name for k in ("workshop", "boot", "train", "lab")):
        return "images/posters/workshop.svg"
    if any(k in name for k in ("sport", "athlet", "tourna", "fit")):
        return "images/posters/sports.svg"
    if any(k in name for k in ("seminar", "career", "lecture", "talk", "research")):
        return "images/posters/seminar.svg"
    return "images/posters/default-event.svg"


def save_event_poster(file_storage) -> Optional[str]:
    """Validate and save an uploaded event poster, returning a persistent path or data URI."""
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_image_file(file_storage.filename):
        raise ValueError("Invalid poster file format. Allowed formats: PNG, JPG, JPEG, WEBP, GIF, SVG.")
    safe_name = secure_filename(file_storage.filename)
    if current_app.config.get("IS_VERCEL"):
        raw_bytes = file_storage.read()
        if len(raw_bytes) > 750 * 1024:
            raise ValueError("On serverless hosting, uploaded posters must be 750 KB or smaller.")
        mime_type, _ = mimetypes.guess_type(safe_name)
        if safe_name.lower().endswith(".svg"):
            mime_type = "image/svg+xml"
        mime_type = mime_type or "image/png"
        encoded = base64.b64encode(raw_bytes).decode("ascii")
        return f"data:{mime_type};base64,{encoded}"

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex[:12]}_{safe_name}"
    dest_path = os.path.join(upload_dir, unique_name)
    file_storage.save(dest_path)
    return f"images/posters/uploads/{unique_name}"


def create_notification(
    user_id: int,
    title: str,
    message: str,
    notification_type: str = "info",
    related_event_id: Optional[int] = None,
    commit: bool = False,
) -> Notification:
    """Create a notification record for a user."""
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        notification_type=notification_type,
        related_event_id=related_event_id,
        is_read=False,
    )
    db.session.add(notif)
    if commit:
        db.session.commit()
    return notif


def notify_admins(
    title: str,
    message: str,
    notification_type: str = "approval",
    related_event_id: Optional[int] = None,
) -> None:
    """Send a notification to all active administrators."""
    admins = User.query.filter_by(role=User.ROLE_ADMIN, is_active=True).all()
    for admin_user in admins:
        create_notification(
            admin_user.id,
            title,
            message,
            notification_type=notification_type,
            related_event_id=related_event_id,
        )


def notify_venue_coordinators(
    title: str,
    message: str,
    notification_type: str = "venue",
    related_event_id: Optional[int] = None,
) -> None:
    """Send a notification to all active venue coordinators."""
    coordinators = User.query.filter_by(
        role=User.ROLE_VENUE_COORDINATOR, is_active=True
    ).all()
    for coord_user in coordinators:
        create_notification(
            coord_user.id,
            title,
            message,
            notification_type=notification_type,
            related_event_id=related_event_id,
        )


def check_venue_overlap(
    venue_id: int,
    booking_date,
    start_time,
    end_time,
    exclude_booking_id: Optional[int] = None,
) -> Optional[VenueBooking]:
    """Return an overlapping approved VenueBooking if one exists, else None."""
    query = VenueBooking.query.filter(
        VenueBooking.venue_id == venue_id,
        VenueBooking.booking_date == booking_date,
        VenueBooking.status == VenueBooking.STATUS_APPROVED,
        VenueBooking.start_time < end_time,
        VenueBooking.end_time > start_time,
    )
    if exclude_booking_id is not None:
        query = query.filter(VenueBooking.id != exclude_booking_id)
    return query.first()


def parse_date(value: str):
    return datetime.strptime(value, "%Y-%m-%d").date()


def parse_time(value: str):
    return datetime.strptime(value, "%H:%M").time()


def parse_datetime_local(value: str):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M")
