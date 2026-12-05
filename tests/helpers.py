"""Shared helpers for the unit tests (in-memory SQLite, fixed clock)."""
from datetime import datetime

from carpool import db, services

NOW = datetime(2030, 1, 1, 7, 0)
RIDE_TIME = "2030-01-02T08:30"
PAST_TIME = "2029-12-31T08:30"


def make_db():
    conn = db.connect(":memory:")
    db.init_schema(conn)
    return conn


def add_user(conn, role="passenger", name=None, email=None, phone="01012345678"):
    name = name or role.title()
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    email = email or "%s%d@campus.test" % (role, count)
    if role == "admin":
        services.ensure_admin(conn, email, "admin123", name)
        return conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()[0]
    return services.register_user(conn, name, email, phone, "secret1", role)


def add_ride(conn, driver_id, area="Nasr City", when=RIDE_TIME, seats=3):
    return services.create_ride(conn, driver_id, area, when, seats, NOW)


def free_seats(conn, ride_id):
    return conn.execute("SELECT free_seats FROM rides WHERE id = ?", (ride_id,)).fetchone()[0]


def booking_status(conn, booking_id):
    return conn.execute("SELECT status FROM bookings WHERE id = ?", (booking_id,)).fetchone()[0]
