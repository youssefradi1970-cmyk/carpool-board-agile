"""Demo data so the app is not empty on first run (test data only)."""
from datetime import datetime, timedelta

from . import services


def seed_demo(conn, now=None):
    """Fill an empty database with demo users, rides and bookings."""
    if conn.execute("SELECT COUNT(*) FROM users WHERE role != 'admin'").fetchone()[0]:
        return False
    now = now or datetime.now()
    tomorrow = (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)

    ahmed = services.register_user(conn, "Ahmed Hassan", "ahmed@campus.test", "01011111111",
                                   "password1", "driver")
    mona = services.register_user(conn, "Mona Adel", "mona@campus.test", "01022222222",
                                  "password1", "driver")
    sara = services.register_user(conn, "Sara Samir", "sara@campus.test", "01033333333",
                                  "password1", "passenger")
    omar = services.register_user(conn, "Omar Khaled", "omar@campus.test", "01044444444",
                                  "password1", "passenger")

    def stamp(hours, minutes=0):
        return (tomorrow + timedelta(hours=hours, minutes=minutes)).strftime(services.DT_FORMAT)

    r1 = services.create_ride(conn, ahmed, "Nasr City", stamp(0), 3, now)
    services.create_ride(conn, ahmed, "Maadi", stamp(1, 30), 2, now)
    services.create_ride(conn, mona, "Heliopolis", stamp(0, 30), 4, now)
    services.create_ride(conn, mona, "Nasr City", stamp(-1), 1, now)

    confirmed = services.request_seat(conn, r1, sara, now)
    services.confirm_booking(conn, confirmed, ahmed, now)
    services.request_seat(conn, r1, omar, now)
    return True
