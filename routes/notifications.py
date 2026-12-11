from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from database.db import db
from models import Notification

notifications_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@notifications_bp.route("/")
@login_required
def index():
    """Notifications center with read/unread filtering."""
    status_filter = request.args.get("filter", "all")
    query = Notification.query.filter_by(user_id=current_user.id)
    if status_filter == "unread":
        query = query.filter_by(is_read=False)
    elif status_filter == "read":
        query = query.filter_by(is_read=True)

    items = query.order_by(Notification.created_at.desc()).all()
    unread_count = Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).count()

    return render_template(
        "notifications/index.html",
        notifications=items,
        unread_count=unread_count,
        status_filter=status_filter,
    )


@notifications_bp.route("/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_read(notif_id: int):
    """Mark a single notification as read."""
    notif = Notification.query.get_or_404(notif_id)
    if notif.user_id != current_user.id:
        from flask import abort
        abort(403)
    notif.is_read = True
    db.session.commit()
    return redirect(request.referrer or url_for("notifications.index"))


@notifications_bp.route("/<int:notif_id>/toggle", methods=["POST"])
@login_required
def toggle_read(notif_id: int):
    """Toggle a notification's read/unread status."""
    notif = Notification.query.get_or_404(notif_id)
    if notif.user_id != current_user.id:
        from flask import abort
        abort(403)
    notif.is_read = not notif.is_read
    db.session.commit()
    return redirect(request.referrer or url_for("notifications.index"))


@notifications_bp.route("/read-all", methods=["POST"])
@login_required
def mark_all_read():
    """Mark all unread notifications for the current user as read."""
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update(
        {"is_read": True}
    )
    db.session.commit()
    flash("All notifications marked as read.", "success")
    return redirect(url_for("notifications.index"))
