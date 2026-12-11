from datetime import datetime, date
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import CheckConstraint, UniqueConstraint
from database.db import db


class User(UserMixin, db.Model):
    """Base user account supporting role-based authentication."""

    __tablename__ = "users"

    ROLE_STUDENT = "student"
    ROLE_ORGANIZER = "organizer"
    ROLE_ADMIN = "admin"
    ROLE_VENUE_COORDINATOR = "venue_coordinator"

    VALID_ROLES = {
        ROLE_STUDENT,
        ROLE_ORGANIZER,
        ROLE_ADMIN,
        ROLE_VENUE_COORDINATOR,
    }

    ROLE_LABELS = {
        ROLE_STUDENT: "Student",
        ROLE_ORGANIZER: "Event Organizer",
        ROLE_ADMIN: "Administrator",
        ROLE_VENUE_COORDINATOR: "Venue Coordinator",
    }

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    role = db.Column(db.String(30), nullable=False, index=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    student_profile = db.relationship(
        "Student", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    organizer_profile = db.relationship(
        "Organizer", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    admin_profile = db.relationship(
        "Administrator", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    coordinator_profile = db.relationship(
        "VenueCoordinator",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    notifications = db.relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="Notification.created_at.desc()",
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def role_label(self) -> str:
        return self.ROLE_LABELS.get(self.role, self.role.replace("_", " ").title())

    @property
    def unread_notifications_count(self) -> int:
        return Notification.query.filter_by(user_id=self.id, is_read=False).count()

    @property
    def dashboard_endpoint(self) -> str:
        mapping = {
            self.ROLE_STUDENT: "student.dashboard",
            self.ROLE_ORGANIZER: "organizer.dashboard",
            self.ROLE_ADMIN: "admin.dashboard",
            self.ROLE_VENUE_COORDINATOR: "venue.dashboard",
        }
        return mapping.get(self.role, "main.index")

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class Student(db.Model):
    """Student profile linked 1-to-1 with User."""

    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    enrollment_number = db.Column(db.String(40), unique=True, nullable=False)
    department = db.Column(db.String(100), nullable=False)
    semester = db.Column(db.Integer, default=1, nullable=False)
    batch_year = db.Column(db.String(20), nullable=True)

    user = db.relationship("User", back_populates="student_profile")
    registrations = db.relationship(
        "Registration", back_populates="student", cascade="all, delete-orphan"
    )
    attendance_records = db.relationship(
        "Attendance", back_populates="student", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("semester >= 1 AND semester <= 12", name="ck_student_semester"),
    )

    def __repr__(self) -> str:
        return f"<Student {self.enrollment_number}>"


class Organizer(db.Model):
    """Event Organizer profile linked 1-to-1 with User."""

    __tablename__ = "organizers"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    department = db.Column(db.String(100), nullable=False)
    designation = db.Column(db.String(100), default="Event Coordinator", nullable=False)
    club_or_society = db.Column(db.String(120), nullable=True)

    user = db.relationship("User", back_populates="organizer_profile")
    events = db.relationship(
        "Event", back_populates="organizer", cascade="all, delete-orphan"
    )
    venue_bookings = db.relationship(
        "VenueBooking", back_populates="organizer", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Organizer {self.club_or_society or self.department}>"


class Administrator(db.Model):
    """Administrator profile linked 1-to-1 with User."""

    __tablename__ = "administrators"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    employee_id = db.Column(db.String(40), unique=True, nullable=False)
    office_location = db.Column(db.String(120), default="Admin Block", nullable=False)

    user = db.relationship("User", back_populates="admin_profile")
    reviewed_events = db.relationship("Event", back_populates="reviewed_by_admin")

    def __repr__(self) -> str:
        return f"<Administrator {self.employee_id}>"


class VenueCoordinator(db.Model):
    """Venue Coordinator profile linked 1-to-1 with User."""

    __tablename__ = "venue_coordinators"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    employee_id = db.Column(db.String(40), unique=True, nullable=False)
    assigned_zone = db.Column(db.String(120), default="Main Campus", nullable=False)

    user = db.relationship("User", back_populates="coordinator_profile")
    reviewed_bookings = db.relationship(
        "VenueBooking", back_populates="reviewed_by_coordinator"
    )

    def __repr__(self) -> str:
        return f"<VenueCoordinator {self.employee_id}>"


class EventCategory(db.Model):
    """Event category managed by administrators."""

    __tablename__ = "event_categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(255), nullable=True)
    color_badge = db.Column(db.String(30), default="primary", nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    events = db.relationship("Event", back_populates="category")

    def __repr__(self) -> str:
        return f"<EventCategory {self.name}>"


class Venue(db.Model):
    """Campus venue managed by venue coordinators."""

    __tablename__ = "venues"

    STATUS_AVAILABLE = "Available"
    STATUS_MAINTENANCE = "Maintenance"
    STATUS_UNAVAILABLE = "Unavailable"
    VALID_STATUSES = [STATUS_AVAILABLE, STATUS_MAINTENANCE, STATUS_UNAVAILABLE]

    VENUE_TYPES = [
        "Auditorium",
        "Seminar Hall",
        "Computer Lab",
        "Conference Room",
        "Open Air Theatre",
        "Sports Complex",
        "Lecture Hall",
    ]

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    location = db.Column(db.String(150), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    venue_type = db.Column(db.String(60), nullable=False)
    availability_status = db.Column(db.String(30), default=STATUS_AVAILABLE, nullable=False)
    description = db.Column(db.Text, nullable=True)
    amenities = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    events = db.relationship("Event", back_populates="venue")
    bookings = db.relationship(
        "VenueBooking", back_populates="venue", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("capacity > 0", name="ck_venue_capacity_positive"),
    )

    @property
    def is_deletable(self) -> bool:
        """Venue can be removed only when it has no active bookings or linked events."""
        active_bookings = VenueBooking.query.filter(
            VenueBooking.venue_id == self.id,
            VenueBooking.status.in_(["Pending", "Approved"]),
        ).count()
        linked_events = Event.query.filter_by(venue_id=self.id).count()
        return active_bookings == 0 and linked_events == 0

    def __repr__(self) -> str:
        return f"<Venue {self.name}>"


class Event(db.Model):
    """Campus event created by an organizer and approved by an administrator."""

    __tablename__ = "events"

    STATUS_DRAFT = "Draft"
    STATUS_PENDING = "Pending"
    STATUS_APPROVED = "Approved"
    STATUS_REJECTED = "Rejected"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category_id = db.Column(
        db.Integer, db.ForeignKey("event_categories.id"), nullable=False
    )
    organizer_id = db.Column(
        db.Integer, db.ForeignKey("organizers.id", ondelete="CASCADE"), nullable=False
    )
    venue_id = db.Column(
        db.Integer, db.ForeignKey("venues.id", ondelete="SET NULL"), nullable=True
    )
    event_date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    max_participants = db.Column(db.Integer, nullable=False)
    registration_deadline = db.Column(db.DateTime, nullable=False)
    poster_image = db.Column(
        db.Text, default="images/posters/default-event.svg", nullable=False
    )
    approval_status = db.Column(
        db.String(30), default=STATUS_DRAFT, nullable=False, index=True
    )
    rejection_reason = db.Column(db.Text, nullable=True)
    reviewed_by_admin_id = db.Column(
        db.Integer, db.ForeignKey("administrators.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    category = db.relationship("EventCategory", back_populates="events")
    organizer = db.relationship("Organizer", back_populates="events")
    venue = db.relationship("Venue", back_populates="events")
    reviewed_by_admin = db.relationship(
        "Administrator", back_populates="reviewed_events"
    )
    registrations = db.relationship(
        "Registration", back_populates="event", cascade="all, delete-orphan"
    )
    venue_bookings = db.relationship("VenueBooking", back_populates="event")
    attendances = db.relationship(
        "Attendance", back_populates="event", cascade="all, delete-orphan"
    )
    notifications = db.relationship("Notification", back_populates="related_event")

    __table_args__ = (
        CheckConstraint("max_participants > 0", name="ck_event_max_participants"),
    )

    @property
    def registered_count(self) -> int:
        return Registration.query.filter_by(
            event_id=self.id, status=Registration.STATUS_REGISTERED
        ).count()

    @property
    def seats_remaining(self) -> int:
        return max(0, self.max_participants - self.registered_count)

    @property
    def is_full(self) -> bool:
        return self.registered_count >= self.max_participants

    @property
    def is_past(self) -> bool:
        now = datetime.now()
        event_end_dt = datetime.combine(self.event_date, self.end_time)
        return event_end_dt < now

    @property
    def is_upcoming(self) -> bool:
        return not self.is_past

    @property
    def is_registration_open(self) -> bool:
        if self.approval_status != self.STATUS_APPROVED:
            return False
        if self.is_past or self.is_full:
            return False
        return datetime.now() <= self.registration_deadline

    @property
    def is_deletable(self) -> bool:
        """Events are eligible for deletion if unapproved/rejected or approved with zero active registrations."""
        if self.approval_status in (self.STATUS_DRAFT, self.STATUS_PENDING, self.STATUS_REJECTED):
            return True
        return self.registered_count == 0 and not self.is_past

    @property
    def attendance_stats(self) -> dict:
        total_registered = self.registered_count
        present_count = (
            Attendance.query.join(Registration)
            .filter(
                Attendance.event_id == self.id,
                Attendance.status == Attendance.STATUS_PRESENT,
                Registration.status == Registration.STATUS_REGISTERED,
            )
            .count()
        )
        absent_count = max(0, total_registered - present_count)
        rate = round((present_count / total_registered) * 100, 1) if total_registered > 0 else 0.0
        return {
            "total_registered": total_registered,
            "present": present_count,
            "absent": absent_count,
            "percentage": rate,
        }

    def __repr__(self) -> str:
        return f"<Event {self.title} ({self.approval_status})>"


class VenueBooking(db.Model):
    """Venue booking request submitted by an organizer and reviewed by a coordinator."""

    __tablename__ = "venue_bookings"

    STATUS_PENDING = "Pending"
    STATUS_APPROVED = "Approved"
    STATUS_REJECTED = "Rejected"
    STATUS_CANCELLED = "Cancelled"

    id = db.Column(db.Integer, primary_key=True)
    venue_id = db.Column(
        db.Integer, db.ForeignKey("venues.id", ondelete="CASCADE"), nullable=False
    )
    event_id = db.Column(
        db.Integer, db.ForeignKey("events.id", ondelete="SET NULL"), nullable=True
    )
    organizer_id = db.Column(
        db.Integer, db.ForeignKey("organizers.id", ondelete="CASCADE"), nullable=False
    )
    booking_date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    purpose = db.Column(db.String(255), nullable=False)
    expected_attendees = db.Column(db.Integer, default=50, nullable=False)
    status = db.Column(db.String(30), default=STATUS_PENDING, nullable=False, index=True)
    coordinator_remarks = db.Column(db.Text, nullable=True)
    reviewed_by_coordinator_id = db.Column(
        db.Integer,
        db.ForeignKey("venue_coordinators.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    venue = db.relationship("Venue", back_populates="bookings")
    event = db.relationship("Event", back_populates="venue_bookings")
    organizer = db.relationship("Organizer", back_populates="venue_bookings")
    reviewed_by_coordinator = db.relationship(
        "VenueCoordinator", back_populates="reviewed_bookings"
    )

    __table_args__ = (
        CheckConstraint("expected_attendees > 0", name="ck_booking_attendees_positive"),
    )

    def has_conflict(self) -> bool:
        """Return True if an approved booking overlaps this slot at the same venue."""
        query = VenueBooking.query.filter(
            VenueBooking.venue_id == self.venue_id,
            VenueBooking.booking_date == self.booking_date,
            VenueBooking.status == self.STATUS_APPROVED,
            VenueBooking.start_time < self.end_time,
            VenueBooking.end_time > self.start_time,
        )
        if self.id is not None:
            query = query.filter(VenueBooking.id != self.id)
        return query.first() is not None

    def __repr__(self) -> str:
        return f"<VenueBooking Venue={self.venue_id} Date={self.booking_date} ({self.status})>"


class Registration(db.Model):
    """Student registration for an approved campus event."""

    __tablename__ = "registrations"

    STATUS_REGISTERED = "Registered"
    STATUS_CANCELLED = "Cancelled"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    event_id = db.Column(
        db.Integer, db.ForeignKey("events.id", ondelete="CASCADE"), nullable=False
    )
    registration_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    status = db.Column(db.String(30), default=STATUS_REGISTERED, nullable=False)
    cancelled_at = db.Column(db.DateTime, nullable=True)

    student = db.relationship("Student", back_populates="registrations")
    event = db.relationship("Event", back_populates="registrations")
    attendance = db.relationship(
        "Attendance",
        back_populates="registration",
        uselist=False,
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("student_id", "event_id", name="uq_student_event_registration"),
    )

    def __repr__(self) -> str:
        return f"<Registration Student={self.student_id} Event={self.event_id} ({self.status})>"


class Attendance(db.Model):
    """Attendance record tied strictly to a valid student event registration."""

    __tablename__ = "attendances"

    STATUS_PRESENT = "Present"
    STATUS_ABSENT = "Absent"

    id = db.Column(db.Integer, primary_key=True)
    registration_id = db.Column(
        db.Integer,
        db.ForeignKey("registrations.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    event_id = db.Column(
        db.Integer, db.ForeignKey("events.id", ondelete="CASCADE"), nullable=False
    )
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    marked_by_organizer_id = db.Column(
        db.Integer, db.ForeignKey("organizers.id", ondelete="SET NULL"), nullable=True
    )
    status = db.Column(db.String(20), default=STATUS_ABSENT, nullable=False)
    marked_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    remarks = db.Column(db.String(200), nullable=True)

    registration = db.relationship("Registration", back_populates="attendance")
    event = db.relationship("Event", back_populates="attendances")
    student = db.relationship("Student", back_populates="attendance_records")
    marked_by_organizer = db.relationship("Organizer")

    def __repr__(self) -> str:
        return f"<Attendance Reg={self.registration_id} ({self.status})>"


class Notification(db.Model):
    """System notification delivered to a user."""

    __tablename__ = "notifications"

    TYPE_REGISTRATION = "registration"
    TYPE_CANCELLATION = "cancellation"
    TYPE_APPROVAL = "approval"
    TYPE_VENUE = "venue"
    TYPE_EVENT_UPDATE = "event_update"
    TYPE_ANNOUNCEMENT = "announcement"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(40), default="info", nullable=False)
    related_event_id = db.Column(
        db.Integer, db.ForeignKey("events.id", ondelete="SET NULL"), nullable=True
    )
    is_read = db.Column(db.Boolean, default=False, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship("User", back_populates="notifications")
    related_event = db.relationship("Event", back_populates="notifications")

    def __repr__(self) -> str:
        return f"<Notification User={self.user_id} Read={self.is_read}>"
