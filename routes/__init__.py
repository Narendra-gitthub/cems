from routes.main import main_bp
from routes.auth import auth_bp
from routes.student import student_bp
from routes.organizer import organizer_bp
from routes.admin import admin_bp
from routes.venue import venue_bp
from routes.notifications import notifications_bp
from routes.reports import reports_bp


def register_blueprints(app):
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(organizer_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(venue_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(reports_bp)
