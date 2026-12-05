"""Web pages (Flask). All rules live in services.py; this file only connects them to HTML."""
import hmac
import secrets
from datetime import datetime
from functools import wraps

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template,
                   request, session, url_for)

from . import services
from .db import get_db
from .services import ServiceError

bp = Blueprint("main", __name__)


# --------------------------------------------------------------------------
# request hooks, filters, decorators
# --------------------------------------------------------------------------
@bp.before_app_request
def load_user():
    user_id = session.get("user_id")
    g.user = services.get_user(get_db(), user_id) if user_id else None
    if user_id and g.user is None:
        session.clear()


@bp.before_app_request
def check_csrf():
    if request.method == "POST" and current_app.config["CSRF_ENABLED"]:
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf_token", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400)


@bp.app_context_processor
def inject_globals():
    def csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        return session["csrf_token"]

    unread = services.unread_count(get_db(), g.user["id"]) if g.get("user") else 0
    return {"current_user": g.get("user"), "unread": unread, "csrf_token": csrf_token}


@bp.app_template_filter("dt")
def format_dt(value):
    try:
        return datetime.fromisoformat(value).strftime("%a %d %b %Y, %H:%M")
    except (TypeError, ValueError):
        return value


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in first.", "error")
            return redirect(url_for("main.login"))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def flash_errors(error):
    for message in error.messages:
        flash(message, "error")


# --------------------------------------------------------------------------
# US-01 / US-02  accounts
# --------------------------------------------------------------------------
@bp.route("/")
def index():
    if g.user:
        return redirect(url_for("main.dashboard"))
    return render_template("home.html")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        try:
            services.register_user(
                get_db(), request.form.get("name"), request.form.get("email"),
                request.form.get("phone"), request.form.get("password"),
                request.form.get("role"),
            )
        except ServiceError as error:
            flash_errors(error)
            return render_template("register.html", form=request.form), 400
        flash("Account created. You can log in now.", "success")
        return redirect(url_for("main.login"))
    return render_template("register.html", form={})


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = services.authenticate(
            get_db(), request.form.get("email"), request.form.get("password")
        )
        if user is None:
            flash("Invalid email or password.", "error")
            return render_template("login.html", form=request.form), 401
        session.clear()
        session["user_id"] = user["id"]
        return redirect(url_for("main.dashboard"))
    return render_template("login.html", form={})


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You are logged out.", "success")
    return redirect(url_for("main.index"))


@bp.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    now = services.now_string()
    stats = {}
    if g.user["role"] == "driver":
        upcoming = [r for r in services.driver_rides(db, g.user["id"])
                    if r["status"] == "active" and r["departure_time"] > now]
        stats["upcoming_rides"] = len(upcoming)
        stats["pending_requests"] = sum(r["pending_count"] for r in upcoming)
    if g.user["role"] != "admin":
        stats["active_bookings"] = len([
            b for b in services.my_bookings(db, g.user["id"])
            if b["status"] in ("pending", "confirmed") and b["departure_time"] > now
        ])
    return render_template("dashboard.html", stats=stats)


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        try:
            services.update_profile(
                get_db(), g.user["id"], request.form.get("name"), request.form.get("phone")
            )
        except ServiceError as error:
            flash_errors(error)
            return render_template("profile.html", form=request.form), 400
        flash("Profile saved.", "success")
        return redirect(url_for("main.profile"))
    return render_template("profile.html", form=g.user)


# --------------------------------------------------------------------------
# US-03 / US-04 / US-05  driver pages
# --------------------------------------------------------------------------
@bp.route("/rides/new", methods=["GET", "POST"])
@role_required("driver")
def new_ride():
    if request.method == "POST":
        try:
            services.create_ride(
                get_db(), g.user["id"], request.form.get("area"),
                request.form.get("departure_time"), request.form.get("seats"),
            )
        except ServiceError as error:
            flash_errors(error)
            return render_template("ride_form.html", form=request.form, editing=False), 400
        flash("Ride posted.", "success")
        return redirect(url_for("main.my_rides"))
    return render_template("ride_form.html", form={}, editing=False)


@bp.route("/rides/mine")
@role_required("driver")
def my_rides():
    rides = services.driver_rides(get_db(), g.user["id"])
    return render_template("my_rides.html", rides=rides, now=services.now_string())


@bp.route("/rides/<int:ride_id>/edit", methods=["GET", "POST"])
@role_required("driver")
def edit_ride(ride_id):
    db = get_db()
    ride = services.get_ride(db, ride_id)
    if ride is None:
        abort(404)
    if ride["driver_id"] != g.user["id"]:
        abort(403)
    if request.method == "POST":
        try:
            services.update_ride(
                db, ride_id, g.user["id"], request.form.get("area"),
                request.form.get("departure_time"), request.form.get("seats"),
            )
        except ServiceError as error:
            flash_errors(error)
            return render_template("ride_form.html", form=request.form, editing=True,
                                   ride=ride), 400
        flash("Ride updated. Confirmed passengers were notified.", "success")
        return redirect(url_for("main.ride_detail", ride_id=ride_id))
    form = {"area": ride["area"], "departure_time": ride["departure_time"],
            "seats": ride["total_seats"]}
    return render_template("ride_form.html", form=form, editing=True, ride=ride)


@bp.route("/rides/<int:ride_id>/cancel", methods=["POST"])
@role_required("driver")
def cancel_ride(ride_id):
    try:
        count = services.cancel_ride(get_db(), ride_id, g.user["id"])
        flash("Ride cancelled. %d booking(s) cancelled and passengers notified." % count,
              "success")
    except ServiceError as error:
        flash_errors(error)
    return redirect(url_for("main.my_rides"))


# --------------------------------------------------------------------------
# US-06 / US-07  search and details
# --------------------------------------------------------------------------
@bp.route("/search")
@login_required
def search():
    area = request.args.get("area", "")
    time_from = request.args.get("time_from", "")
    time_to = request.args.get("time_to", "")
    rides = []
    try:
        rides = services.search_rides(get_db(), area, time_from, time_to)
    except ServiceError as error:
        flash_errors(error)
    return render_template("search.html", rides=rides, area=area,
                           time_from=time_from, time_to=time_to)


@bp.route("/rides/<int:ride_id>")
@login_required
def ride_detail(ride_id):
    db = get_db()
    ride = services.get_ride(db, ride_id)
    if ride is None:
        abort(404)
    is_driver = ride["driver_id"] == g.user["id"]
    bookings = services.ride_bookings(db, ride_id, g.user["id"]) if is_driver else []
    mine = []
    if not is_driver and g.user["role"] != "admin":
        mine = services.my_bookings(db, g.user["id"], ride_id)
    departed = ride["departure_time"] <= services.now_string()
    can_request = (not is_driver and g.user["role"] != "admin" and ride["status"] == "active"
                   and not departed and ride["free_seats"] > 0
                   and not any(b["status"] in ("pending", "confirmed") for b in mine))
    return render_template("ride_detail.html", ride=ride, is_driver=is_driver,
                           bookings=bookings, mine=mine, departed=departed,
                           can_request=can_request)


# --------------------------------------------------------------------------
# US-08 .. US-12  booking pages
# --------------------------------------------------------------------------
@bp.route("/rides/<int:ride_id>/book", methods=["POST"])
@login_required
def book(ride_id):
    try:
        services.request_seat(get_db(), ride_id, g.user["id"])
        flash("Seat requested. The driver was notified.", "success")
    except ServiceError as error:
        flash_errors(error)
    return redirect(url_for("main.ride_detail", ride_id=ride_id))


def _driver_action(action, booking_id, success_message):
    try:
        ride_id = action(get_db(), booking_id, g.user["id"])
        flash(success_message, "success")
    except ServiceError as error:
        flash_errors(error)
        booking = get_db().execute(
            "SELECT ride_id FROM bookings WHERE id = ?", (booking_id,)
        ).fetchone()
        if booking is None:
            abort(404)
        ride_id = booking["ride_id"]
    return redirect(url_for("main.ride_detail", ride_id=ride_id))


@bp.route("/bookings/<int:booking_id>/confirm", methods=["POST"])
@role_required("driver")
def confirm_booking(booking_id):
    return _driver_action(services.confirm_booking, booking_id, "Booking confirmed.")


@bp.route("/bookings/<int:booking_id>/reject", methods=["POST"])
@role_required("driver")
def reject_booking(booking_id):
    return _driver_action(services.reject_booking, booking_id, "Booking rejected.")


@bp.route("/bookings/mine")
@login_required
def my_bookings():
    bookings = services.my_bookings(get_db(), g.user["id"])
    return render_template("my_bookings.html", bookings=bookings, now=services.now_string())


@bp.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    try:
        services.cancel_booking(get_db(), booking_id, g.user["id"])
        flash("Booking cancelled. The driver was notified.", "success")
    except ServiceError as error:
        flash_errors(error)
    return redirect(url_for("main.my_bookings"))


# --------------------------------------------------------------------------
# US-14 / US-15  notifications and moderation
# --------------------------------------------------------------------------
@bp.route("/notifications")
@login_required
def notifications():
    db = get_db()
    items = [dict(row) for row in services.list_notifications(db, g.user["id"])]
    services.mark_all_read(db, g.user["id"])
    return render_template("notifications.html", items=items)


@bp.route("/admin/rides")
@role_required("admin")
def admin_rides():
    return render_template("admin_rides.html", rides=services.all_rides(get_db()))


@bp.route("/admin/rides/<int:ride_id>/remove", methods=["POST"])
@role_required("admin")
def admin_remove_ride(ride_id):
    try:
        count = services.remove_ride(get_db(), ride_id, g.user["id"])
        flash("Ride removed. %d booking(s) cancelled and everyone notified." % count, "success")
    except ServiceError as error:
        flash_errors(error)
    return redirect(url_for("main.admin_rides"))


@bp.app_errorhandler(403)
def forbidden(_error):
    text = "You are not allowed to open this page."
    return render_template("error.html", code=403, text=text), 403


@bp.app_errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, text="Page not found."), 404


@bp.app_errorhandler(400)
def bad_request(_error):
    text = "Bad request. Please go back and try again."
    return render_template("error.html", code=400, text=text), 400
