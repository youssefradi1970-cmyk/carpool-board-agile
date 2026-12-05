"""Business logic for the Commuter Carpool Board.

There is no Flask code in this file, so every rule can be unit-tested (TDD)
and described in Gherkin (BDD) with a plain SQLite connection.
"""
import re
import sqlite3
from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

DT_FORMAT = "%Y-%m-%dT%H:%M"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9 ]{7,15}$")
SELF_REGISTER_ROLES = ("driver", "passenger")
MAX_SEATS = 8


class ServiceError(Exception):
    """A rule was broken. `messages` is a list of user-friendly texts."""

    def __init__(self, messages):
        if isinstance(messages, str):
            messages = [messages]
        self.messages = list(messages)
        super().__init__(" ".join(self.messages))


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def now_string(now=None):
    return (now or datetime.now()).strftime(DT_FORMAT)


def parse_datetime(value):
    try:
        return datetime.fromisoformat((value or "").strip()).strftime(DT_FORMAT)
    except ValueError:
        raise ServiceError("Enter a valid date and time.")


def _label(ride):
    return "%s at %s" % (ride["area"], ride["departure_time"].replace("T", " "))


def _notify(db, user_id, message, now=None):
    db.execute(
        "INSERT INTO notifications (user_id, message, created_at) VALUES (?, ?, ?)",
        (user_id, message, now_string(now)),
    )


def _get_ride_or_fail(db, ride_id):
    ride = db.execute("SELECT * FROM rides WHERE id = ?", (ride_id,)).fetchone()
    if ride is None:
        raise ServiceError("Ride not found.")
    return ride


def _get_booking_or_fail(db, booking_id):
    booking = db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
    if booking is None:
        raise ServiceError("Booking not found.")
    return booking


def _validate_phone(phone):
    if not phone:
        return "Phone number is required."
    if not PHONE_RE.match(phone):
        return "Enter a valid phone number (7-15 digits)."
    return None


# --------------------------------------------------------------------------
# US-01 / US-02  accounts and profile
# --------------------------------------------------------------------------
def register_user(db, name, email, phone, password, role):
    name = (name or "").strip()
    email = (email or "").strip().lower()
    phone = (phone or "").strip()
    role = (role or "").strip()
    errors = []
    if not name:
        errors.append("Name is required.")
    if not email:
        errors.append("Email is required.")
    elif not EMAIL_RE.match(email):
        errors.append("Enter a valid email address.")
    phone_error = _validate_phone(phone)
    if phone_error:
        errors.append(phone_error)
    if not password:
        errors.append("Password is required.")
    elif len(password) < 6:
        errors.append("Password must be at least 6 characters.")
    if role not in SELF_REGISTER_ROLES:
        errors.append("Choose a role: driver or passenger.")
    if errors:
        raise ServiceError(errors)
    try:
        with db:
            cur = db.execute(
                "INSERT INTO users (name, email, phone, password_hash, role) "
                "VALUES (?, ?, ?, ?, ?)",
                (name, email, phone, generate_password_hash(password), role),
            )
    except sqlite3.IntegrityError:
        raise ServiceError("This email is already registered.")
    return cur.lastrowid


def ensure_admin(db, email, password, name="Admin"):
    """Create the admin account if it does not exist (admins cannot self-register)."""
    if db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        return
    with db:
        db.execute(
            "INSERT INTO users (name, email, phone, password_hash, role) "
            "VALUES (?, ?, ?, ?, 'admin')",
            (name, email, "0000000000", generate_password_hash(password)),
        )


def authenticate(db, email, password):
    user = db.execute(
        "SELECT * FROM users WHERE email = ?", ((email or "").strip().lower(),)
    ).fetchone()
    if user is not None and check_password_hash(user["password_hash"], password or ""):
        return user
    return None


def get_user(db, user_id):
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def update_profile(db, user_id, name, phone):
    name = (name or "").strip()
    phone = (phone or "").strip()
    errors = []
    if not name:
        errors.append("Name is required.")
    phone_error = _validate_phone(phone)
    if phone_error:
        errors.append(phone_error)
    if errors:
        raise ServiceError(errors)
    with db:
        db.execute("UPDATE users SET name = ?, phone = ? WHERE id = ?", (name, phone, user_id))


# --------------------------------------------------------------------------
# US-03 / US-04 / US-05  offering rides
# --------------------------------------------------------------------------
def _validate_ride_fields(area, departure_time, seats, now):
    errors = []
    area = (area or "").strip()
    if not area:
        errors.append("Area is required.")
    departure = None
    if not (departure_time or "").strip():
        errors.append("Departure time is required.")
    else:
        try:
            departure = parse_datetime(departure_time)
        except ServiceError as exc:
            errors.extend(exc.messages)
    seat_count = None
    if seats is None or str(seats).strip() == "":
        errors.append("Number of free seats is required.")
    else:
        try:
            seat_count = int(seats)
        except (TypeError, ValueError):
            errors.append("Free seats must be a whole number.")
        else:
            if seat_count < 1:
                errors.append("Free seats must be at least 1.")
            elif seat_count > MAX_SEATS:
                errors.append("A ride can have at most %d seats." % MAX_SEATS)
    if departure and departure <= now_string(now):
        errors.append("Departure time must be in the future.")
    if errors:
        raise ServiceError(errors)
    return area, departure, seat_count


def create_ride(db, driver_id, area, departure_time, seats, now=None):
    driver = get_user(db, driver_id)
    if driver is None or driver["role"] != "driver":
        raise ServiceError("Only drivers can offer rides.")
    area, departure, seat_count = _validate_ride_fields(area, departure_time, seats, now)
    with db:
        cur = db.execute(
            "INSERT INTO rides (driver_id, area, departure_time, total_seats, free_seats) "
            "VALUES (?, ?, ?, ?, ?)",
            (driver_id, area, departure, seat_count, seat_count),
        )
    return cur.lastrowid


def driver_rides(db, driver_id):
    return db.execute(
        "SELECT r.*, (SELECT COUNT(*) FROM bookings b "
        "WHERE b.ride_id = r.id AND b.status = 'pending') AS pending_count "
        "FROM rides r WHERE r.driver_id = ? AND r.status != 'removed' "
        "ORDER BY r.departure_time",
        (driver_id,),
    ).fetchall()


def get_ride(db, ride_id):
    return db.execute(
        "SELECT r.*, u.name AS driver_name FROM rides r "
        "JOIN users u ON u.id = r.driver_id WHERE r.id = ?",
        (ride_id,),
    ).fetchone()


def update_ride(db, ride_id, driver_id, area, departure_time, total_seats, now=None):
    ride = _get_ride_or_fail(db, ride_id)
    if ride["driver_id"] != driver_id:
        raise ServiceError("You can only edit your own rides.")
    if ride["status"] != "active" or ride["departure_time"] <= now_string(now):
        raise ServiceError("Only upcoming rides can be edited.")
    area, departure, seats = _validate_ride_fields(area, departure_time, total_seats, now)
    confirmed = db.execute(
        "SELECT COUNT(*) FROM bookings WHERE ride_id = ? AND status = 'confirmed'", (ride_id,)
    ).fetchone()[0]
    if seats < confirmed:
        raise ServiceError(
            "Seats cannot be fewer than the %d confirmed booking(s)." % confirmed
        )
    with db:
        db.execute(
            "UPDATE rides SET area = ?, departure_time = ?, total_seats = ?, free_seats = ? "
            "WHERE id = ?",
            (area, departure, seats, seats - confirmed, ride_id),
        )
        updated = dict(ride, area=area, departure_time=departure)
        passengers = db.execute(
            "SELECT passenger_id FROM bookings WHERE ride_id = ? AND status = 'confirmed'",
            (ride_id,),
        ).fetchall()
        for row in passengers:
            _notify(db, row["passenger_id"], "Your ride was updated: %s." % _label(updated), now)


def ride_bookings(db, ride_id, driver_id):
    """Bookings on a ride, for its driver. Phone numbers only for confirmed bookings."""
    ride = _get_ride_or_fail(db, ride_id)
    if ride["driver_id"] != driver_id:
        raise ServiceError("You can only see bookings on your own rides.")
    return db.execute(
        "SELECT b.id, b.status, b.passenger_id, u.name AS passenger_name, "
        "CASE WHEN b.status = 'confirmed' THEN u.phone END AS phone "
        "FROM bookings b JOIN users u ON u.id = b.passenger_id WHERE b.ride_id = ? "
        "ORDER BY CASE b.status WHEN 'pending' THEN 0 WHEN 'confirmed' THEN 1 ELSE 2 END, b.id",
        (ride_id,),
    ).fetchall()


# --------------------------------------------------------------------------
# US-06 / US-07  searching
# --------------------------------------------------------------------------
def search_rides(db, area="", time_from="", time_to="", now=None):
    sql = (
        "SELECT r.*, u.name AS driver_name FROM rides r JOIN users u ON u.id = r.driver_id "
        "WHERE r.status = 'active' AND r.free_seats > 0 AND r.departure_time > ?"
    )
    params = [now_string(now)]
    if (area or "").strip():
        sql += " AND LOWER(r.area) LIKE ?"
        params.append("%" + area.strip().lower() + "%")
    if (time_from or "").strip():
        sql += " AND r.departure_time >= ?"
        params.append(parse_datetime(time_from))
    if (time_to or "").strip():
        sql += " AND r.departure_time <= ?"
        params.append(parse_datetime(time_to))
    sql += " ORDER BY r.departure_time"
    return db.execute(sql, params).fetchall()


# --------------------------------------------------------------------------
# US-08 .. US-11  booking
# --------------------------------------------------------------------------
def request_seat(db, ride_id, passenger_id, now=None):
    ride = _get_ride_or_fail(db, ride_id)
    passenger = get_user(db, passenger_id)
    if passenger is None or passenger["role"] == "admin":
        raise ServiceError("Admins cannot book rides.")
    if ride["driver_id"] == passenger_id:
        raise ServiceError("You cannot book your own ride.")
    if ride["status"] != "active" or ride["departure_time"] <= now_string(now):
        raise ServiceError("This ride is no longer available.")
    if ride["free_seats"] <= 0:
        raise ServiceError("This ride is full.")
    active = db.execute(
        "SELECT 1 FROM bookings WHERE ride_id = ? AND passenger_id = ? "
        "AND status IN ('pending', 'confirmed')",
        (ride_id, passenger_id),
    ).fetchone()
    if active:
        raise ServiceError("You already have an active booking on this ride.")
    with db:
        cur = db.execute(
            "INSERT INTO bookings (ride_id, passenger_id, created_at) VALUES (?, ?, ?)",
            (ride_id, passenger_id, now_string(now)),
        )
        _notify(
            db, ride["driver_id"],
            "%s requested a seat on your ride: %s." % (passenger["name"], _label(ride)), now,
        )
    return cur.lastrowid


def _own_booking_for_driver(db, booking_id, driver_id):
    booking = _get_booking_or_fail(db, booking_id)
    ride = _get_ride_or_fail(db, booking["ride_id"])
    if ride["driver_id"] != driver_id:
        raise ServiceError("You can only manage bookings on your own rides.")
    return booking, ride


def confirm_booking(db, booking_id, driver_id, now=None):
    booking, ride = _own_booking_for_driver(db, booking_id, driver_id)
    if booking["status"] != "pending":
        raise ServiceError("Only pending bookings can be confirmed.")
    if ride["status"] != "active":
        raise ServiceError("This ride is no longer available.")
    with db:
        # The WHERE clause is what guarantees free seats never go below zero.
        cur = db.execute(
            "UPDATE rides SET free_seats = free_seats - 1 WHERE id = ? AND free_seats > 0",
            (ride["id"],),
        )
        if cur.rowcount == 0:
            raise ServiceError("No free seats left on this ride.")
        db.execute("UPDATE bookings SET status = 'confirmed' WHERE id = ?", (booking_id,))
        _notify(
            db, booking["passenger_id"],
            "Your booking was confirmed: %s. You can now see the driver's phone number."
            % _label(ride), now,
        )
    return ride["id"]


def reject_booking(db, booking_id, driver_id, now=None):
    booking, ride = _own_booking_for_driver(db, booking_id, driver_id)
    if booking["status"] != "pending":
        raise ServiceError("Only pending bookings can be rejected.")
    with db:
        db.execute("UPDATE bookings SET status = 'rejected' WHERE id = ?", (booking_id,))
        _notify(
            db, booking["passenger_id"],
            "Your booking was rejected: %s." % _label(ride), now,
        )
    return ride["id"]


def my_bookings(db, passenger_id, ride_id=None):
    """A passenger's bookings. The driver's phone is only returned once confirmed."""
    sql = (
        "SELECT b.id, b.status, b.ride_id, r.area, r.departure_time, r.status AS ride_status, "
        "d.name AS driver_name, "
        "CASE WHEN b.status = 'confirmed' THEN d.phone END AS driver_phone "
        "FROM bookings b JOIN rides r ON r.id = b.ride_id "
        "JOIN users d ON d.id = r.driver_id WHERE b.passenger_id = ?"
    )
    params = [passenger_id]
    if ride_id is not None:
        sql += " AND b.ride_id = ?"
        params.append(ride_id)
    sql += " ORDER BY r.departure_time DESC, b.id DESC"
    return db.execute(sql, params).fetchall()


# --------------------------------------------------------------------------
# US-12 / US-13 / US-15  cancelling and moderation
# --------------------------------------------------------------------------
def cancel_booking(db, booking_id, passenger_id, now=None):
    booking = _get_booking_or_fail(db, booking_id)
    if booking["passenger_id"] != passenger_id:
        raise ServiceError("You can only cancel your own bookings.")
    ride = _get_ride_or_fail(db, booking["ride_id"])
    if booking["status"] not in ("pending", "confirmed"):
        raise ServiceError("Only pending or confirmed bookings can be cancelled.")
    if ride["departure_time"] <= now_string(now):
        raise ServiceError("This ride has already departed.")
    passenger = get_user(db, passenger_id)
    with db:
        if booking["status"] == "confirmed":
            db.execute("UPDATE rides SET free_seats = free_seats + 1 WHERE id = ?", (ride["id"],))
        db.execute("UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,))
        _notify(
            db, ride["driver_id"],
            "%s cancelled a booking on your ride: %s." % (passenger["name"], _label(ride)), now,
        )


def _close_ride(db, ride, new_status, message, now):
    """Mark the ride cancelled/removed, cancel its bookings and notify the passengers."""
    affected = db.execute(
        "SELECT id, passenger_id FROM bookings WHERE ride_id = ? "
        "AND status IN ('pending', 'confirmed')",
        (ride["id"],),
    ).fetchall()
    db.execute("UPDATE rides SET status = ? WHERE id = ?", (new_status, ride["id"]))
    db.execute(
        "UPDATE bookings SET status = 'cancelled' WHERE ride_id = ? "
        "AND status IN ('pending', 'confirmed')",
        (ride["id"],),
    )
    for row in affected:
        _notify(db, row["passenger_id"], message, now)
    return len(affected)


def cancel_ride(db, ride_id, driver_id, now=None):
    ride = _get_ride_or_fail(db, ride_id)
    if ride["driver_id"] != driver_id:
        raise ServiceError("You can only cancel your own rides.")
    if ride["status"] != "active":
        raise ServiceError("This ride is already cancelled.")
    if ride["departure_time"] <= now_string(now):
        raise ServiceError("This ride has already departed.")
    with db:
        return _close_ride(db, ride, "cancelled", "The ride was cancelled: %s." % _label(ride), now)


def remove_ride(db, ride_id, admin_id, now=None):
    admin = get_user(db, admin_id)
    if admin is None or admin["role"] != "admin":
        raise ServiceError("Only admins can remove rides.")
    ride = _get_ride_or_fail(db, ride_id)
    if ride["status"] == "removed":
        raise ServiceError("This ride was already removed.")
    with db:
        count = _close_ride(
            db, ride, "removed",
            "The ride was removed by an admin: %s." % _label(ride), now,
        )
        _notify(
            db, ride["driver_id"],
            "Your ride was removed by an admin: %s." % _label(ride), now,
        )
    return count


def all_rides(db):
    return db.execute(
        "SELECT r.*, u.name AS driver_name, "
        "(SELECT COUNT(*) FROM bookings b WHERE b.ride_id = r.id "
        "AND b.status IN ('pending', 'confirmed')) AS active_bookings "
        "FROM rides r JOIN users u ON u.id = r.driver_id ORDER BY r.departure_time DESC"
    ).fetchall()


# --------------------------------------------------------------------------
# US-14  notifications
# --------------------------------------------------------------------------
def unread_count(db, user_id):
    return db.execute(
        "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0", (user_id,)
    ).fetchone()[0]


def list_notifications(db, user_id):
    return db.execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC", (user_id,)
    ).fetchall()


def mark_all_read(db, user_id):
    with db:
        db.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))


def mark_read(db, notification_id, user_id):
    with db:
        db.execute(
            "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
            (notification_id, user_id),
        )
