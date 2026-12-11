import os
from datetime import datetime
from flask import Flask, render_template, url_for
from flask_login import LoginManager, current_user
from sqlalchemy.exc import IntegrityError
from config import Config, INSTANCE_DIR, UPLOAD_FOLDER
from database.db import db
from database.seed import seed_database
from models import Notification, User
from routes import register_blueprints
from utils.helpers import generate_csrf_token, validate_csrf_token


login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Please sign in to access this page."
login_manager.login_message_category = "warning"


@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(User, int(user_id))


def create_app(config_class=Config) -> Flask:
    """Application factory for Campus Event Management System (CEMS)."""
    os.makedirs(INSTANCE_DIR, exist_ok=True)
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    app = Flask(__name__, instance_path=INSTANCE_DIR)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    register_blueprints(app)

    @app.before_request
    def csrf_protect():
        if app.config.get("WTF_CSRF_ENABLED", True):
            validate_csrf_token()

    @app.context_processor
    def inject_globals():
        recent_notifs = []
        unread_count = 0
        if current_user.is_authenticated:
            unread_count = Notification.query.filter_by(
                user_id=current_user.id, is_read=False
            ).count()
            recent_notifs = (
                Notification.query.filter_by(user_id=current_user.id)
                .order_by(Notification.created_at.desc())
                .limit(5)
                .all()
            )
        def poster_url(path: str) -> str:
            if not path:
                return url_for("static", filename="images/posters/default-event.svg")
            if path.startswith("/") or path.startswith("http") or path.startswith("data:"):
                return path
            return url_for("static", filename=path)

        return {
            "csrf_token": generate_csrf_token,
            "poster_url": poster_url,
            "unread_notifications_count": unread_count,
            "navbar_notifications": recent_notifs,
            "current_year": datetime.now().year,
        }

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    @app.cli.command("init-db")
    def init_db_command():
        """Create database tables and seed realistic sample data."""
        db.create_all()
        seeded = seed_database(force=False)
        if seeded:
            print("Database initialized and seeded with sample data.")
        else:
            print("Database already initialized.")

    @app.cli.command("reset-db")
    def reset_db_command():
        """Drop all tables, recreate schema, and re-seed sample data."""
        seed_database(force=True)
        print("Database reset and re-seeded successfully.")

    with app.app_context():
        db.create_all()
        try:
            seed_database(force=False)
        except IntegrityError:
            db.session.rollback()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
