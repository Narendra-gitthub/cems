# Campus Event Management System (CEMS)

A complete, role-based **Campus Event Management System (CEMS)** web application built with **Python Flask**, **Flask-SQLAlchemy**, **Flask-Login**, **Bootstrap 5**, **Chart.js**, and **SQLite** as an academic Software Requirements Specification (SRS) implementation.

---

## Technology Stack

- **Backend:** Python 3.10+, Flask, Flask-SQLAlchemy, Flask-Login, Werkzeug
- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5, Bootstrap Icons, Chart.js, Jinja2
- **Database:** SQLite (`instance/cems.db`) with enforced foreign keys and relational constraints

---

## Project Structure

```text
cems/
├── app.py                  # Flask application factory, CSRF protection, CLI commands
├── config.py               # App configuration, SQLite URI, upload rules
├── models.py               # Normalized SQLAlchemy ORM models & constraints
├── requirements.txt        # Python dependencies
├── README.md               # Documentation & demo credentials
├── database/
│   ├── __init__.py
│   ├── db.py               # SQLAlchemy instance & SQLite PRAGMA foreign_keys=ON
│   └── seed.py             # Sample data initializer for all roles & modules
├── routes/
│   ├── __init__.py
│   ├── main.py             # Home, Events Listing, Event Details, Profile
│   ├── auth.py             # Login, Registration, Logout
│   ├── student.py          # Student Dashboard, Registration & Cancellation
│   ├── organizer.py        # Event CRUD, Submissions, Registrations, Attendance, Venues
│   ├── admin.py            # Approvals, Users, Categories, Venue Monitoring, Announcements
│   ├── venue.py            # Venue Management, Booking Approvals, Overlap Prevention
│   ├── notifications.py    # Notification Center (Read/Unread)
│   └── reports.py          # Dynamic Chart.js Analytics & CSV Reports
├── utils/
│   ├── __init__.py
│   ├── decorators.py       # Role-based access control decorator
│   └── helpers.py          # CSRF, notifications, poster upload, overlap check
├── templates/              # Jinja2 templates across all 19+ pages
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   └── images/
├── tests/
│   └── test_cems.py        # Automated unittest suite
└── instance/               # Runtime SQLite database storage
```

---

## Installation & Running Locally on Windows

### 1. Prerequisites
Ensure **Python 3.10+** and `pip` are installed and added to your Windows `PATH`.

### 2. Navigate to Project Folder & Create Virtual Environment
Open PowerShell inside the project folder (`c:\Users\Lenovo\Documents\cems`):

```powershell
cd C:\Users\Lenovo\Documents\cems
python -m venv venv
```

### 3. Install Dependencies

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

*(Using `.\venv\Scripts\python.exe -m pip` works even when Windows Application Control or PowerShell execution policy blocks `pip.exe` or `Activate.ps1`.)*

### 4. Run the Application
The SQLite database (`instance/cems.db`) is automatically created and seeded with realistic sample data on first startup:

```powershell
.\venv\Scripts\python.exe app.py
```

Open your browser at: **http://127.0.0.1:5000**

### Optional Database CLI Commands
```powershell
.\venv\Scripts\python.exe -m flask --app app init-db    # Initialize & seed if empty
.\venv\Scripts\python.exe -m flask --app app reset-db   # Drop all tables and re-seed fresh sample data
```

### Run Automated Tests
```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Deploying to GitHub + Vercel

This repository is pre-configured with [`vercel.json`](vercel.json) and serverless-safe paths in [`config.py`](config.py):

1. Push the project files to a GitHub repository (excluding `venv/` and `instance/`, already listed in `.gitignore`).
2. Import the GitHub repository in **Vercel** and click **Deploy**.
3. **Database persistence (Recommended):**
   - Without extra setup, Vercel runs a temporary `/tmp/cems.db` SQLite database seeded with all demo accounts (data resets on cold starts).
   - For **permanent cloud persistence**, create a free PostgreSQL database (e.g. **Neon** or **Supabase**) and add two Environment Variables in Vercel Project Settings:
     - `DATABASE_URL` = your PostgreSQL connection string
     - `CEMS_SECRET_KEY` = a strong random secret string
   - Redeploy once, and CEMS will automatically create all tables and seed the sample data into PostgreSQL.

---

## Sample Demo Login Credentials

The Login page (`/auth/login`) also includes one-click autofill buttons for all four roles:

| Role | Email | Password | Sample User |
| :--- | :--- | :--- | :--- |
| **Student** | `student@cems.edu` | `Student@123` | Aarav Sharma (`BT23CSE001`) |
| **Event Organizer** | `organizer@cems.edu` | `Organizer@123` | Dr. Priya Nair (`ACM & IEEE`) |
| **Administrator** | `admin@cems.edu` | `Admin@123` | Prof. Rajesh Verma |
| **Venue Coordinator** | `venue@cems.edu` | `Venue@123` | Suresh Kulkarni |

Additional seeded accounts:
- Cultural Organizer: `cultural@cems.edu` / `Organizer@123`
- Additional Students: `ananya.iyer@cems.edu`, `rohan.gupta@cems.edu`, `sneha.patel@cems.edu` / `Student@123`

---

## Implemented SRS Rules & Modules

1. **Role-Based Access Control (RBAC):** Users are restricted strictly to their role's dashboards and actions; unauthorized routes return `403 Forbidden`.
2. **Event Approval Gate:** Unapproved (`Draft`, `Pending`, `Rejected`) events never appear in the public catalog or student browse views until an Administrator approves them.
3. **Registration Constraints:** Duplicate student registrations for the same event are blocked at both application and database (`UniqueConstraint`) levels, and registrations are blocked once `max_participants` or `registration_deadline` is reached.
4. **Venue Double-Booking Prevention:** Time-interval overlap checks (`start_time < existing.end_time AND end_time > existing.start_time`) prevent conflicting reservations on the same venue and date.
5. **Attendance Management:** Attendance records are strictly tied to active `Registration` records (`registration_id` unique foreign key), displaying total attendance, percentage rates, and downloadable CSV reports.
6. **Notifications:** Automatically generated for event registration, cancellation, event approval/rejection (with reason), venue booking approval/rejection, event date/venue updates, and announcements.
7. **Dynamic Chart.js Analytics:** Live database queries power charts for events by category, monthly trends, registration capacity, attendance rates, and venue utilization.
