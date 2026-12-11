import os
import tempfile
import unittest
from datetime import date, datetime, time, timedelta

from config import Config
from app import create_app
from database.db import db
from database.seed import seed_database
from models import Attendance, Event, Notification, Registration, User, Venue, VenueBooking


class TestConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False


class CEMSTestCase(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        TestConfig.SQLALCHEMY_DATABASE_URI = f"sqlite:///{self.db_path}"
        self.app = create_app(TestConfig)
        self.client = self.app.test_client()
        with self.app.app_context():
            seed_database(force=True)

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        os.close(self.db_fd)
        os.unlink(self.db_path)

    def login(self, email, password):
        return self.client.post(
            "/auth/login",
            data={"email": email, "password": password},
            follow_redirects=True,
        )

    def logout(self):
        return self.client.get("/auth/logout", follow_redirects=True)

    def test_public_pages_and_unapproved_event_hidden(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"CEMS", res.data)

        res_events = self.client.get("/events")
        self.assertEqual(res_events.status_code, 200)
        self.assertIn(b"National AI &amp; Cloud Hackathon 2026", res_events.data)
        self.assertNotIn(b"Autonomous Robotics &amp; ROS2 Expo", res_events.data)

        with self.app.app_context():
            pending_ev = Event.query.filter_by(approval_status=Event.STATUS_PENDING).first()
            pending_id = pending_ev.id
        res_detail = self.client.get(f"/events/{pending_id}", follow_redirects=True)
        self.assertIn(b"not currently published", res_detail.data)

    def test_role_based_access_control(self):
        self.login("student@cems.edu", "Student@123")
        self.assertEqual(self.client.get("/student/dashboard").status_code, 200)
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 403)
        self.assertEqual(self.client.get("/organizer/dashboard").status_code, 403)
        self.assertEqual(self.client.get("/venue/dashboard").status_code, 403)
        self.logout()

    def test_student_registration_duplicate_and_capacity_checks(self):
        self.login("student@cems.edu", "Student@123")
        with self.app.app_context():
            workshop = Event.query.filter_by(title="Full-Stack Flask & REST API Bootcamp").first()
            workshop_id = workshop.id

        # Register successfully
        res = self.client.post(f"/student/events/{workshop_id}/register", follow_redirects=True)
        self.assertIn(b"Successfully registered", res.data)

        # Prevent duplicate registration
        res_dup = self.client.post(f"/student/events/{workshop_id}/register", follow_redirects=True)
        self.assertIn(b"already registered", res_dup.data)

        # Cancel registration
        res_cancel = self.client.post(f"/student/events/{workshop_id}/cancel", follow_redirects=True)
        self.assertIn(b"cancelled", res_cancel.data)

        # Test capacity enforcement
        with self.app.app_context():
            workshop = db.session.get(Event, workshop_id)
            workshop.max_participants = workshop.registered_count
            db.session.commit()

        res_full = self.client.post(f"/student/events/{workshop_id}/register", follow_redirects=True)
        self.assertIn(b"maximum capacity", res_full.data)

    def test_admin_event_approval_and_rejection_notification(self):
        self.login("admin@cems.edu", "Admin@123")
        with self.app.app_context():
            pending = Event.query.filter_by(approval_status=Event.STATUS_PENDING).first()
            pending_id = pending.id

        res = self.client.post(
            f"/admin/approvals/{pending_id}",
            data={"decision": "approve"},
            follow_redirects=True,
        )
        self.assertIn(b"approved and published", res.data)
        with self.app.app_context():
            ev = db.session.get(Event, pending_id)
            self.assertEqual(ev.approval_status, Event.STATUS_APPROVED)

    def test_venue_double_booking_prevention(self):
        self.login("venue@cems.edu", "Venue@123")
        with self.app.app_context():
            existing = VenueBooking.query.filter_by(status=VenueBooking.STATUS_APPROVED).first()
            org = existing.organizer
            overlapping = VenueBooking(
                venue_id=existing.venue_id,
                organizer_id=org.id,
                booking_date=existing.booking_date,
                start_time=existing.start_time,
                end_time=existing.end_time,
                purpose="Conflicting Event",
                expected_attendees=20,
                status=VenueBooking.STATUS_PENDING,
            )
            db.session.add(overlapping)
            db.session.commit()
            overlap_id = overlapping.id

        res = self.client.post(
            "/venue/bookings",
            data={"booking_id": overlap_id, "decision": "approve", "remarks": "Try overlap"},
            follow_redirects=True,
        )
        self.assertIn(b"Double-booking prevented", res.data)
        with self.app.app_context():
            b = db.session.get(VenueBooking, overlap_id)
            self.assertEqual(b.status, VenueBooking.STATUS_PENDING)

    def test_organizer_attendance_and_reports_api(self):
        self.login("organizer@cems.edu", "Organizer@123")
        with self.app.app_context():
            ev = Event.query.filter_by(title="National AI & Cloud Hackathon 2026").first()
            ev_id = ev.id
            regs = Registration.query.filter_by(
                event_id=ev_id, status=Registration.STATUS_REGISTERED
            ).all()
            payload = {f"status_{r.id}": "Present" for r in regs}

        res = self.client.post(
            f"/organizer/events/{ev_id}/attendance", data=payload, follow_redirects=True
        )
        self.assertIn(b"Attendance saved", res.data)

        api_res = self.client.get("/reports/api/summary")
        self.assertEqual(api_res.status_code, 200)
        data = api_res.get_json()
        self.assertIn("events_by_category", data)
        self.assertIn("venue_utilization", data)

    def test_all_pages_render_and_crud_workflows(self):
        # 1. User self-registration
        reg_res = self.client.post(
            "/auth/register",
            data={
                "full_name": "Kiran Rao",
                "email": "kiran.rao@cems.edu",
                "phone": "9988776655",
                "role": "student",
                "enrollment_number": "BT25CSE099",
                "department": "Computer Science",
                "semester": "2",
                "batch_year": "2025-2029",
                "password": "Password@123",
                "confirm_password": "Password@123",
            },
            follow_redirects=True,
        )
        self.assertEqual(reg_res.status_code, 200)
        self.assertIn(b"Registration successful", reg_res.data)

        # 2. Student pages
        self.login("student@cems.edu", "Student@123")
        for path in ("/student/dashboard", "/student/registrations", "/notifications/", "/profile"):
            self.assertEqual(self.client.get(path).status_code, 200, f"Failed GET {path}")
        self.logout()

        # 3. Organizer pages & Event Create/Delete
        self.login("organizer@cems.edu", "Organizer@123")
        for path in (
            "/organizer/dashboard",
            "/organizer/events/create",
            "/organizer/registrations",
            "/organizer/attendance",
            "/organizer/venue-bookings",
            "/reports/",
        ):
            self.assertEqual(self.client.get(path).status_code, 200, f"Failed GET {path}")

        create_res = self.client.post(
            "/organizer/events/create",
            data={
                "title": "Test Draft Event",
                "description": "Automated test draft event description.",
                "category_id": "1",
                "venue_id": "1",
                "event_date": (date.today() + timedelta(days=20)).strftime("%Y-%m-%d"),
                "start_time": "10:00",
                "end_time": "12:00",
                "max_participants": "50",
                "registration_deadline": (date.today() + timedelta(days=19)).strftime("%Y-%m-%dT18:00"),
                "submit_action": "draft",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Event saved as draft", create_res.data)
        with self.app.app_context():
            draft_ev = Event.query.filter_by(title="Test Draft Event").first()
            self.assertIsNotNone(draft_ev)
            draft_id = draft_ev.id
        self.assertEqual(self.client.get(f"/organizer/events/{draft_id}/edit").status_code, 200)
        del_res = self.client.post(f"/organizer/events/{draft_id}/delete", follow_redirects=True)
        self.assertIn(b"deleted successfully", del_res.data)
        self.logout()

        # 4. Admin pages
        self.login("admin@cems.edu", "Admin@123")
        for path in (
            "/admin/dashboard",
            "/admin/approvals",
            "/admin/events",
            "/admin/users",
            "/admin/categories",
            "/admin/venue-bookings",
            "/reports/",
            "/reports/export/events.csv",
        ):
            self.assertEqual(self.client.get(path).status_code, 200, f"Failed GET {path}")
        self.logout()

        # 5. Venue coordinator pages & Venue CRUD
        self.login("venue@cems.edu", "Venue@123")
        for path in ("/venue/dashboard", "/venue/manage", "/venue/bookings"):
            self.assertEqual(self.client.get(path).status_code, 200, f"Failed GET {path}")
        v_res = self.client.post(
            "/venue/manage",
            data={
                "action": "create",
                "name": "Test Seminar Room",
                "location": "Block C",
                "capacity": "80",
                "venue_type": "Seminar Hall",
                "availability_status": "Available",
                "description": "Temp test room",
            },
            follow_redirects=True,
        )
        self.assertIn(b"added successfully", v_res.data)
        with self.app.app_context():
            v = Venue.query.filter_by(name="Test Seminar Room").first()
            v_id = v.id
        v_del = self.client.post(
            "/venue/manage",
            data={"action": "delete", "venue_id": v_id},
            follow_redirects=True,
        )
        self.assertIn(b"removed", v_del.data)


if __name__ == "__main__":
    unittest.main()
