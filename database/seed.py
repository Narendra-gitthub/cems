from datetime import date, datetime, time, timedelta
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
    Venue,
    VenueBooking,
    VenueCoordinator,
)


def seed_database(force: bool = False) -> bool:
    """Populate the database with realistic sample data if empty (or when forced)."""
    if not force and User.query.first() is not None:
        return False

    if force:
        db.drop_all()
        db.create_all()

    today = date.today()
    now = datetime.now()

    # ------------------------------------------------------------------
    # 1. Users & Role Profiles
    # ------------------------------------------------------------------
    admin_user = User(
        full_name="Prof. Rajesh Verma",
        email="admin@cems.edu",
        phone="+91-9876500101",
        role=User.ROLE_ADMIN,
        is_active=True,
    )
    admin_user.set_password("Admin@123")
    db.session.add(admin_user)
    db.session.flush()
    admin_profile = Administrator(
        user_id=admin_user.id,
        employee_id="ADM-1001",
        office_location="Administrative Block, Room 204",
    )
    db.session.add(admin_profile)

    vc_user = User(
        full_name="Suresh Kulkarni",
        email="venue@cems.edu",
        phone="+91-9876500102",
        role=User.ROLE_VENUE_COORDINATOR,
        is_active=True,
    )
    vc_user.set_password("Venue@123")
    db.session.add(vc_user)
    db.session.flush()
    vc_profile = VenueCoordinator(
        user_id=vc_user.id,
        employee_id="VNC-2001",
        assigned_zone="Central & Academic Campus",
    )
    db.session.add(vc_profile)

    org1_user = User(
        full_name="Dr. Priya Nair",
        email="organizer@cems.edu",
        phone="+91-9876500103",
        role=User.ROLE_ORGANIZER,
        is_active=True,
    )
    org1_user.set_password("Organizer@123")
    db.session.add(org1_user)
    db.session.flush()
    org1_profile = Organizer(
        user_id=org1_user.id,
        department="Computer Science & Engineering",
        designation="Faculty Advisor",
        club_or_society="ACM & IEEE Student Chapter",
    )
    db.session.add(org1_profile)

    org2_user = User(
        full_name="Meera Deshmukh",
        email="cultural@cems.edu",
        phone="+91-9876500104",
        role=User.ROLE_ORGANIZER,
        is_active=True,
    )
    org2_user.set_password("Organizer@123")
    db.session.add(org2_user)
    db.session.flush()
    org2_profile = Organizer(
        user_id=org2_user.id,
        department="Student Affairs & Culture",
        designation="Cultural Secretary",
        club_or_society="Campus Arts & Cultural Council",
    )
    db.session.add(org2_profile)

    students_data = [
        ("Aarav Sharma", "student@cems.edu", "+91-9876500201", "BT23CSE001", "Computer Science & Engineering", 6, "2023-2027"),
        ("Ananya Iyer", "ananya.iyer@cems.edu", "+91-9876500202", "BT23CSE014", "Computer Science & Engineering", 6, "2023-2027"),
        ("Rohan Gupta", "rohan.gupta@cems.edu", "+91-9876500203", "BT23ECE022", "Electronics & Communication", 6, "2023-2027"),
        ("Sneha Patel", "sneha.patel@cems.edu", "+91-9876500204", "BT24IT009", "Information Technology", 4, "2024-2028"),
        ("Kabir Malhotra", "kabir.m@cems.edu", "+91-9876500205", "BT22ME031", "Mechanical Engineering", 8, "2022-2026"),
        ("Diya Krishnan", "diya.k@cems.edu", "+91-9876500206", "BT24CSE045", "Computer Science & Engineering", 4, "2024-2028"),
    ]
    student_profiles = []
    for full_name, email, phone, enroll, dept, sem, batch in students_data:
        u = User(
            full_name=full_name,
            email=email,
            phone=phone,
            role=User.ROLE_STUDENT,
            is_active=True,
        )
        u.set_password("Student@123")
        db.session.add(u)
        db.session.flush()
        sp = Student(
            user_id=u.id,
            enrollment_number=enroll,
            department=dept,
            semester=sem,
            batch_year=batch,
        )
        db.session.add(sp)
        student_profiles.append(sp)

    db.session.flush()

    # ------------------------------------------------------------------
    # 2. Event Categories
    # ------------------------------------------------------------------
    categories_data = [
        ("Technical", "Hackathons, coding contests, AI/ML symposia, and tech talks.", "primary"),
        ("Workshop", "Hands-on technical bootcamps, lab sessions, and skill workshops.", "info"),
        ("Cultural", "Music, drama, fine arts, annual fests, and cultural showcases.", "warning"),
        ("Seminar & Talk", "Academic lectures, guest keynotes, and research colloquia.", "secondary"),
        ("Sports", "Inter-departmental tournaments, athletics, and fitness events.", "success"),
        ("Career & Placement", "Resume clinics, alumni panels, and industry readiness drives.", "dark"),
    ]
    categories = {}
    for name, desc, badge in categories_data:
        cat = EventCategory(name=name, description=desc, color_badge=badge, is_active=True)
        db.session.add(cat)
        categories[name] = cat
    db.session.flush()

    # ------------------------------------------------------------------
    # 3. Campus Venues
    # ------------------------------------------------------------------
    venues_data = [
        (
            "Sir C.V. Raman Auditorium",
            "Academic Block A, Ground Floor",
            450,
            "Auditorium",
            Venue.STATUS_AVAILABLE,
            "Flagship university auditorium with tiered seating, dual 4K projection, and stage lighting.",
            "Dolby Audio, Dual Projectors, Stage Lighting, Green Rooms, Wi-Fi",
        ),
        (
            "Turing Seminar Hall",
            "CSE & IT Building, 2nd Floor",
            150,
            "Seminar Hall",
            Venue.STATUS_AVAILABLE,
            "Modern air-conditioned seminar hall ideal for technical talks, guest lectures, and paper presentations.",
            "Smart Podium, HD Projector, Lapel Mics, Video Conferencing",
        ),
        (
            "Innovation & AI Lab 302",
            "Technology Tower, 3rd Floor",
            60,
            "Computer Lab",
            Venue.STATUS_AVAILABLE,
            "Equipped with 60 high-performance workstations for coding bootcamps and hands-on workshops.",
            "60 Workstations, High-Speed LAN, Interactive Display",
        ),
        (
            "Central Amphitheatre",
            "Main Campus Quad",
            600,
            "Open Air Theatre",
            Venue.STATUS_AVAILABLE,
            "Open-air stone amphitheatre suited for cultural fests, orientations, and large gatherings.",
            "Open Stage, Acoustic Towers, Floodlights",
        ),
        (
            "Boardroom & Conference Suite",
            "Administrative Block, 1st Floor",
            40,
            "Conference Room",
            Venue.STATUS_AVAILABLE,
            "Executive meeting space for placement panels, club summits, and faculty roundtables.",
            "Conference Table, Telepresence System, Whiteboard",
        ),
        (
            "University Sports Arena",
            "West Campus Athletic Complex",
            300,
            "Sports Complex",
            Venue.STATUS_MAINTENANCE,
            "Indoor multi-sport court facility currently undergoing floor resurfacing.",
            "Badminton Courts, Basketball Court, Scoreboard, Locker Rooms",
        ),
    ]
    venues = {}
    for v_name, loc, cap, v_type, status, desc, amenities in venues_data:
        v = Venue(
            name=v_name,
            location=loc,
            capacity=cap,
            venue_type=v_type,
            availability_status=status,
            description=desc,
            amenities=amenities,
        )
        db.session.add(v)
        venues[v_name] = v
    db.session.flush()

    # ------------------------------------------------------------------
    # 4. Events (Past, Upcoming Approved, Pending, Rejected, Draft)
    # ------------------------------------------------------------------
    events_spec = [
        {
            "key": "hackathon",
            "title": "National AI & Cloud Hackathon 2026",
            "description": (
                "A 24-hour flagship engineering hackathon bringing together student innovators to build "
                "real-world solutions in Generative AI, Smart Campus IoT, and FinTech. Teams will receive "
                "mentorship from industry architects and compete for cash prizes and internship fast-tracks."
            ),
            "category": categories["Technical"],
            "organizer": org1_profile,
            "venue": venues["Sir C.V. Raman Auditorium"],
            "event_date": today + timedelta(days=10),
            "start_time": time(9, 0),
            "end_time": time(18, 0),
            "max_participants": 120,
            "registration_deadline": datetime.combine(today + timedelta(days=8), time(23, 59)),
            "poster_image": "images/posters/tech-symposium.svg",
            "approval_status": Event.STATUS_APPROVED,
            "reviewed_by_admin": admin_profile,
            "reviewed_at": now - timedelta(days=4),
        },
        {
            "key": "fullstack_workshop",
            "title": "Full-Stack Flask & REST API Bootcamp",
            "description": (
                "Hands-on technical workshop covering Python Flask architecture, SQLAlchemy ORM modeling, "
                "role-based authentication, and deploying scalable web applications. Bring your laptop; "
                "certificates of completion will be awarded to all attendees."
            ),
            "category": categories["Workshop"],
            "organizer": org1_profile,
            "venue": venues["Innovation & AI Lab 302"],
            "event_date": today + timedelta(days=5),
            "start_time": time(14, 0),
            "end_time": time(17, 30),
            "max_participants": 50,
            "registration_deadline": datetime.combine(today + timedelta(days=4), time(18, 0)),
            "poster_image": "images/posters/workshop.svg",
            "approval_status": Event.STATUS_APPROVED,
            "reviewed_by_admin": admin_profile,
            "reviewed_at": now - timedelta(days=3),
        },
        {
            "key": "cultural_eve",
            "title": "Aurora Annual Cultural Fiesta & Symphony",
            "description": (
                "An evening celebrating music, classical and contemporary dance, theatre, and student bands "
                "under the stars at the Central Amphitheatre. Open to all departments with food stalls and art exhibits."
            ),
            "category": categories["Cultural"],
            "organizer": org2_profile,
            "venue": venues["Central Amphitheatre"],
            "event_date": today + timedelta(days=18),
            "start_time": time(17, 30),
            "end_time": time(21, 30),
            "max_participants": 400,
            "registration_deadline": datetime.combine(today + timedelta(days=16), time(20, 0)),
            "poster_image": "images/posters/cultural-fest.svg",
            "approval_status": Event.STATUS_APPROVED,
            "reviewed_by_admin": admin_profile,
            "reviewed_at": now - timedelta(days=2),
        },
        {
            "key": "placement_seminar",
            "title": "Systems Design & Campus Placement Readiness Seminar",
            "description": (
                "Senior engineering alumni share practical strategies on cracking technical interviews, "
                "building high-impact resumes, and mastering distributed systems fundamentals for final-year placements."
            ),
            "category": categories["Career & Placement"],
            "organizer": org1_profile,
            "venue": venues["Turing Seminar Hall"],
            "event_date": today + timedelta(days=3),
            "start_time": time(10, 30),
            "end_time": time(13, 0),
            "max_participants": 100,
            "registration_deadline": datetime.combine(today + timedelta(days=2), time(21, 0)),
            "poster_image": "images/posters/seminar.svg",
            "approval_status": Event.STATUS_APPROVED,
            "reviewed_by_admin": admin_profile,
            "reviewed_at": now - timedelta(days=5),
        },
        {
            "key": "past_cybersec",
            "title": "Cybersecurity & Ethical Hacking Colloquium",
            "description": (
                "Expert-led symposium exploring OWASP Top 10 web vulnerabilities, network defense, and CTF "
                "challenges for undergraduate computer science students."
            ),
            "category": categories["Technical"],
            "organizer": org1_profile,
            "venue": venues["Turing Seminar Hall"],
            "event_date": today - timedelta(days=14),
            "start_time": time(10, 0),
            "end_time": time(13, 0),
            "max_participants": 120,
            "registration_deadline": datetime.combine(today - timedelta(days=16), time(23, 59)),
            "poster_image": "images/posters/tech-symposium.svg",
            "approval_status": Event.STATUS_APPROVED,
            "reviewed_by_admin": admin_profile,
            "reviewed_at": now - timedelta(days=25),
        },
        {
            "key": "past_leadership",
            "title": "Inter-Department Debate & Leadership Summit",
            "description": (
                "A structured parliamentary debate and student leadership workshop focused on policy, "
                "communication, and campus governance."
            ),
            "category": categories["Seminar & Talk"],
            "organizer": org2_profile,
            "venue": venues["Boardroom & Conference Suite"],
            "event_date": today - timedelta(days=35),
            "start_time": time(14, 0),
            "end_time": time(16, 30),
            "max_participants": 40,
            "registration_deadline": datetime.combine(today - timedelta(days=37), time(18, 0)),
            "poster_image": "images/posters/seminar.svg",
            "approval_status": Event.STATUS_APPROVED,
            "reviewed_by_admin": admin_profile,
            "reviewed_at": now - timedelta(days=42),
        },
        {
            "key": "pending_robotics",
            "title": "Autonomous Robotics & ROS2 Expo",
            "description": (
                "Showcase of autonomous rovers, drone navigation prototypes, and hands-on ROS2 simulation "
                "demonstrations hosted by the Robotics Research Group."
            ),
            "category": categories["Technical"],
            "organizer": org1_profile,
            "venue": venues["Sir C.V. Raman Auditorium"],
            "event_date": today + timedelta(days=24),
            "start_time": time(10, 0),
            "end_time": time(16, 0),
            "max_participants": 200,
            "registration_deadline": datetime.combine(today + timedelta(days=22), time(23, 59)),
            "poster_image": "images/posters/tech-symposium.svg",
            "approval_status": Event.STATUS_PENDING,
            "reviewed_by_admin": None,
            "reviewed_at": None,
        },
        {
            "key": "pending_athletics",
            "title": "Spring Inter-Department Athletics Meet",
            "description": (
                "Track and field trials, relay races, and fitness challenges across all B.Tech departments."
            ),
            "category": categories["Sports"],
            "organizer": org2_profile,
            "venue": venues["Central Amphitheatre"],
            "event_date": today + timedelta(days=28),
            "start_time": time(7, 30),
            "end_time": time(12, 30),
            "max_participants": 250,
            "registration_deadline": datetime.combine(today + timedelta(days=26), time(20, 0)),
            "poster_image": "images/posters/sports.svg",
            "approval_status": Event.STATUS_PENDING,
            "reviewed_by_admin": None,
            "reviewed_at": None,
        },
        {
            "key": "rejected_concert",
            "title": "Late-Night DJ & Acoustic Jam",
            "description": "Informal midnight music showcase requested during mid-semester examination week.",
            "category": categories["Cultural"],
            "organizer": org2_profile,
            "venue": venues["Central Amphitheatre"],
            "event_date": today + timedelta(days=12),
            "start_time": time(20, 0),
            "end_time": time(23, 30),
            "max_participants": 300,
            "registration_deadline": datetime.combine(today + timedelta(days=11), time(18, 0)),
            "poster_image": "images/posters/cultural-fest.svg",
            "approval_status": Event.STATUS_REJECTED,
            "rejection_reason": "Conflicts with mid-semester academic schedule and campus quiet hours after 21:30.",
            "reviewed_by_admin": admin_profile,
            "reviewed_at": now - timedelta(days=1),
        },
        {
            "key": "draft_cloud",
            "title": "Docker & Kubernetes Campus Lab",
            "description": "Container orchestration lab for third-year B.Tech Computer Science students.",
            "category": categories["Workshop"],
            "organizer": org1_profile,
            "venue": venues["Innovation & AI Lab 302"],
            "event_date": today + timedelta(days=32),
            "start_time": time(14, 0),
            "end_time": time(17, 0),
            "max_participants": 55,
            "registration_deadline": datetime.combine(today + timedelta(days=30), time(23, 59)),
            "poster_image": "images/posters/workshop.svg",
            "approval_status": Event.STATUS_DRAFT,
            "reviewed_by_admin": None,
            "reviewed_at": None,
        },
    ]

    events = {}
    for spec in events_spec:
        ev = Event(
            title=spec["title"],
            description=spec["description"],
            category_id=spec["category"].id,
            organizer_id=spec["organizer"].id,
            venue_id=spec["venue"].id if spec["venue"] else None,
            event_date=spec["event_date"],
            start_time=spec["start_time"],
            end_time=spec["end_time"],
            max_participants=spec["max_participants"],
            registration_deadline=spec["registration_deadline"],
            poster_image=spec["poster_image"],
            approval_status=spec["approval_status"],
            rejection_reason=spec.get("rejection_reason"),
            reviewed_by_admin_id=(
                spec["reviewed_by_admin"].id if spec["reviewed_by_admin"] else None
            ),
            reviewed_at=spec["reviewed_at"],
        )
        db.session.add(ev)
        events[spec["key"]] = ev
    db.session.flush()

    # ------------------------------------------------------------------
    # 5. Venue Bookings
    # ------------------------------------------------------------------
    bookings_data = [
        (
            venues["Sir C.V. Raman Auditorium"],
            events["hackathon"],
            org1_profile,
            events["hackathon"].event_date,
            time(8, 30),
            time(18, 30),
            "National AI & Cloud Hackathon 2026 - Main Stage & Seating",
            120,
            VenueBooking.STATUS_APPROVED,
            "Approved with AV support and standby power.",
            vc_profile,
        ),
        (
            venues["Innovation & AI Lab 302"],
            events["fullstack_workshop"],
            org1_profile,
            events["fullstack_workshop"].event_date,
            time(13, 30),
            time(18, 0),
            "Full-Stack Flask & REST API Bootcamp",
            50,
            VenueBooking.STATUS_APPROVED,
            "Lab systems pre-imaged with Python 3.11 and VS Code.",
            vc_profile,
        ),
        (
            venues["Central Amphitheatre"],
            events["cultural_eve"],
            org2_profile,
            events["cultural_eve"].event_date,
            time(16, 30),
            time(22, 0),
            "Aurora Annual Cultural Fiesta & Symphony",
            400,
            VenueBooking.STATUS_APPROVED,
            "Stage lighting and campus security clearance granted.",
            vc_profile,
        ),
        (
            venues["Turing Seminar Hall"],
            events["placement_seminar"],
            org1_profile,
            events["placement_seminar"].event_date,
            time(10, 0),
            time(13, 30),
            "Systems Design & Campus Placement Readiness Seminar",
            100,
            VenueBooking.STATUS_APPROVED,
            "Confirmed for morning slot.",
            vc_profile,
        ),
        (
            venues["Turing Seminar Hall"],
            events["past_cybersec"],
            org1_profile,
            events["past_cybersec"].event_date,
            time(9, 30),
            time(13, 30),
            "Cybersecurity & Ethical Hacking Colloquium",
            120,
            VenueBooking.STATUS_APPROVED,
            "Completed smoothly.",
            vc_profile,
        ),
        (
            venues["Sir C.V. Raman Auditorium"],
            events["pending_robotics"],
            org1_profile,
            events["pending_robotics"].event_date,
            time(9, 30),
            time(16, 30),
            "Autonomous Robotics & ROS2 Expo",
            200,
            VenueBooking.STATUS_PENDING,
            None,
            None,
        ),
        (
            venues["Central Amphitheatre"],
            events["pending_athletics"],
            org2_profile,
            events["pending_athletics"].event_date,
            time(7, 0),
            time(13, 0),
            "Spring Inter-Department Athletics Meet Opening",
            250,
            VenueBooking.STATUS_PENDING,
            None,
            None,
        ),
    ]
    for venue, ev, org, b_date, s_t, e_t, purpose, exp, status, remarks, coord in bookings_data:
        vb = VenueBooking(
            venue_id=venue.id,
            event_id=ev.id if ev else None,
            organizer_id=org.id,
            booking_date=b_date,
            start_time=s_t,
            end_time=e_t,
            purpose=purpose,
            expected_attendees=exp,
            status=status,
            coordinator_remarks=remarks,
            reviewed_by_coordinator_id=coord.id if coord else None,
            reviewed_at=now - timedelta(days=2) if coord else None,
        )
        db.session.add(vb)

    # ------------------------------------------------------------------
    # 6. Registrations & Attendance
    # ------------------------------------------------------------------
    # Demo student (index 0) registered for hackathon, placement_seminar, past_cybersec, past_leadership
    # Other students distributed across upcoming and past events
    reg_pairs = [
        (0, "hackathon", Registration.STATUS_REGISTERED),
        (1, "hackathon", Registration.STATUS_REGISTERED),
        (2, "hackathon", Registration.STATUS_REGISTERED),
        (3, "hackathon", Registration.STATUS_REGISTERED),
        (4, "hackathon", Registration.STATUS_REGISTERED),
        (1, "fullstack_workshop", Registration.STATUS_REGISTERED),
        (2, "fullstack_workshop", Registration.STATUS_REGISTERED),
        (5, "fullstack_workshop", Registration.STATUS_REGISTERED),
        (0, "placement_seminar", Registration.STATUS_REGISTERED),
        (1, "placement_seminar", Registration.STATUS_REGISTERED),
        (3, "placement_seminar", Registration.STATUS_REGISTERED),
        (4, "placement_seminar", Registration.STATUS_REGISTERED),
        (2, "cultural_eve", Registration.STATUS_REGISTERED),
        (3, "cultural_eve", Registration.STATUS_REGISTERED),
        (5, "cultural_eve", Registration.STATUS_REGISTERED),
        # Past events (with attendance)
        (0, "past_cybersec", Registration.STATUS_REGISTERED),
        (1, "past_cybersec", Registration.STATUS_REGISTERED),
        (2, "past_cybersec", Registration.STATUS_REGISTERED),
        (3, "past_cybersec", Registration.STATUS_REGISTERED),
        (4, "past_cybersec", Registration.STATUS_REGISTERED),
        (5, "past_cybersec", Registration.STATUS_REGISTERED),
        (0, "past_leadership", Registration.STATUS_REGISTERED),
        (1, "past_leadership", Registration.STATUS_REGISTERED),
        (4, "past_leadership", Registration.STATUS_REGISTERED),
        (5, "past_leadership", Registration.STATUS_REGISTERED),
    ]

    registrations_map = {}
    for s_idx, ev_key, status in reg_pairs:
        st = student_profiles[s_idx]
        ev = events[ev_key]
        reg = Registration(
            student_id=st.id,
            event_id=ev.id,
            status=status,
            registration_date=now - timedelta(days=3 if ev.is_upcoming else 20),
        )
        db.session.add(reg)
        registrations_map[(s_idx, ev_key)] = reg
    db.session.flush()

    # Attendance for past_cybersec (5 Present, 1 Absent) and past_leadership (3 Present, 1 Absent)
    past_attendance = [
        ((0, "past_cybersec"), Attendance.STATUS_PRESENT, org1_profile, "Checked in on time"),
        ((1, "past_cybersec"), Attendance.STATUS_PRESENT, org1_profile, "Checked in on time"),
        ((2, "past_cybersec"), Attendance.STATUS_PRESENT, org1_profile, "Participated in CTF"),
        ((3, "past_cybersec"), Attendance.STATUS_ABSENT, org1_profile, "Did not attend"),
        ((4, "past_cybersec"), Attendance.STATUS_PRESENT, org1_profile, "Checked in on time"),
        ((5, "past_cybersec"), Attendance.STATUS_PRESENT, org1_profile, "Checked in on time"),
        ((0, "past_leadership"), Attendance.STATUS_PRESENT, org2_profile, "Speaker panelist"),
        ((1, "past_leadership"), Attendance.STATUS_PRESENT, org2_profile, "Attended full session"),
        ((4, "past_leadership"), Attendance.STATUS_ABSENT, org2_profile, "Excused absence"),
        ((5, "past_leadership"), Attendance.STATUS_PRESENT, org2_profile, "Attended full session"),
    ]
    for key, att_status, org, remarks in past_attendance:
        reg = registrations_map[key]
        att = Attendance(
            registration_id=reg.id,
            event_id=reg.event_id,
            student_id=reg.student_id,
            marked_by_organizer_id=org.id,
            status=att_status,
            remarks=remarks,
            marked_at=now - timedelta(days=14 if "cybersec" in key[1] else 35),
        )
        db.session.add(att)

    # ------------------------------------------------------------------
    # 7. Notifications for Demo Accounts
    # ------------------------------------------------------------------
    notifications_spec = [
        (
            student_profiles[0].user_id,
            "Registration Confirmed: National AI & Cloud Hackathon 2026",
            "Your registration for National AI & Cloud Hackathon 2026 at Sir C.V. Raman Auditorium has been confirmed.",
            Notification.TYPE_REGISTRATION,
            events["hackathon"].id,
            False,
        ),
        (
            student_profiles[0].user_id,
            "Reminder: Systems Design & Campus Placement Readiness Seminar",
            "The seminar starts in 3 days at 10:30 AM in Turing Seminar Hall. Please carry your university ID card.",
            Notification.TYPE_ANNOUNCEMENT,
            events["placement_seminar"].id,
            False,
        ),
        (
            student_profiles[0].user_id,
            "Attendance Marked: Cybersecurity & Ethical Hacking Colloquium",
            "Your attendance was recorded as Present for Cybersecurity & Ethical Hacking Colloquium.",
            Notification.TYPE_EVENT_UPDATE,
            events["past_cybersec"].id,
            True,
        ),
        (
            org1_user.id,
            "Event Approved: National AI & Cloud Hackathon 2026",
            "Administrator Prof. Rajesh Verma approved your event 'National AI & Cloud Hackathon 2026'. It is now visible to students.",
            Notification.TYPE_APPROVAL,
            events["hackathon"].id,
            False,
        ),
        (
            org1_user.id,
            "Venue Booking Approved: Innovation & AI Lab 302",
            "Venue Coordinator Suresh Kulkarni approved your booking for Full-Stack Flask & REST API Bootcamp.",
            Notification.TYPE_VENUE,
            events["fullstack_workshop"].id,
            False,
        ),
        (
            org2_user.id,
            "Event Rejected: Late-Night DJ & Acoustic Jam",
            "Your event submission was rejected. Reason: Conflicts with mid-semester academic schedule and campus quiet hours after 21:30.",
            Notification.TYPE_APPROVAL,
            events["rejected_concert"].id,
            False,
        ),
        (
            admin_user.id,
            "2 Events Awaiting Administrative Approval",
            "Autonomous Robotics & ROS2 Expo and Spring Inter-Department Athletics Meet have been submitted for review.",
            Notification.TYPE_APPROVAL,
            events["pending_robotics"].id,
            False,
        ),
        (
            vc_user.id,
            "2 Pending Venue Booking Requests",
            "Organizers have requested Sir C.V. Raman Auditorium and Central Amphitheatre for upcoming events.",
            Notification.TYPE_VENUE,
            events["pending_robotics"].id,
            False,
        ),
    ]
    for u_id, title, msg, n_type, ev_id, is_read in notifications_spec:
        db.session.add(
            Notification(
                user_id=u_id,
                title=title,
                message=msg,
                notification_type=n_type,
                related_event_id=ev_id,
                is_read=is_read,
            )
        )

    db.session.commit()
    return True
