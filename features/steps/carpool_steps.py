from behave import given, then, when

from carpool import services
from carpool.services import ServiceError

RIDE_TIME = "2030-01-02T08:30"
DRIVER_PHONE = "01011111111"
SARA_PHONE = "01033333333"


def _email(name):
    return "%s@campus.test" % name.lower()


def _register(context, name, role, email=None):
    phone = DRIVER_PHONE if role == "driver" else SARA_PHONE
    context.users[name] = services.register_user(
        context.db, name, email or _email(name), phone, "secret1", role)


def _attempt(context, action, *args):
    context.error = None
    try:
        return action(*args)
    except ServiceError as error:
        context.error = str(error)
        return None


def _driver(context):
    return next(uid for uid in context.users.values()
                if services.get_user(context.db, uid)["role"] == "driver")


def _free_seats(context):
    return services.get_ride(context.db, context.ride_id)["free_seats"]


# ---- accounts ------------------------------------------------------------
@given('"{name}" is registered as a passenger with email "{email}"')
def step_registered_with_email(context, name, email):
    _register(context, name, "passenger", email)


@when('"{name}" registers as a passenger with email "{email}"')
def step_register(context, name, email):
    context.new_user = _attempt(
        context, services.register_user, context.db, name, email, SARA_PHONE, "secret1",
        "passenger")


@then("the registration succeeds")
def step_registration_ok(context):
    assert context.error is None, context.error
    assert context.new_user is not None


@then('"{email}" can log in with the right password')
def step_can_login(context, email):
    assert services.authenticate(context.db, email, "secret1") is not None
    assert services.authenticate(context.db, email, "wrong") is None


# ---- setup ---------------------------------------------------------------
@given('a driver "{name}" has offered a ride from "{area}" with {seats:d} free seat')
@given('a driver "{name}" has offered a ride from "{area}" with {seats:d} free seats')
def step_driver_offers(context, name, area, seats):
    _register(context, name, "driver")
    context.ride_id = services.create_ride(
        context.db, context.users[name], area, RIDE_TIME, seats, context.now)


@given('"{name}" has also offered a ride from "{area}" at "{when}"')
def step_also_offered(context, name, area, when):
    services.create_ride(context.db, context.users[name], area, when, 2, context.now)


@given('"{name}" is registered as a passenger')
def step_passenger_registered(context, name):
    _register(context, name, "passenger")


# ---- booking actions -----------------------------------------------------
@given('"{name}" has requested a seat on the ride')
def step_has_requested(context, name):
    context.bookings[name] = services.request_seat(
        context.db, context.ride_id, context.users[name], context.now)


@when('"{name}" requests a seat on the ride')
def step_requests(context, name):
    booking = _attempt(context, services.request_seat, context.db, context.ride_id,
                       context.users[name], context.now)
    if booking:
        context.bookings[name] = booking


@given('the driver confirms the booking of "{name}"')
@when('the driver confirms the booking of "{name}"')
def step_confirm(context, name):
    _attempt(context, services.confirm_booking, context.db, context.bookings[name],
             _driver(context), context.now)


@when('"{name}" cancels her booking')
def step_cancel_booking(context, name):
    _attempt(context, services.cancel_booking, context.db, context.bookings[name],
             context.users[name], context.now)


@when("the driver cancels the ride")
def step_cancel_ride(context):
    _attempt(context, services.cancel_ride, context.db, context.ride_id, _driver(context),
             context.now)


# ---- searching -----------------------------------------------------------
@when('searching for rides in "{area}"')
def step_search(context, area):
    context.results = services.search_rides(context.db, area, now=context.now)


@then('searching for rides in "{area}" finds nothing')
def step_search_nothing(context, area):
    assert services.search_rides(context.db, area, now=context.now) == []


@then("{count:d} rides are found")
def step_count_rides(context, count):
    assert len(context.results) == count, len(context.results)


@then('the first ride departs at "{when}"')
def step_first_ride(context, when):
    assert context.results[0]["departure_time"] == when


# ---- checks --------------------------------------------------------------
@then('the action is rejected with "{text}"')
def step_rejected(context, text):
    assert context.error is not None, "expected an error but the action succeeded"
    assert text.lower() in context.error.lower(), context.error


@then("the ride has {seats:d} free seats")
def step_free_seats(context, seats):
    assert _free_seats(context) == seats, _free_seats(context)


@then('the booking of "{name}" is "{status}"')
def step_booking_status(context, name, status):
    row = context.db.execute("SELECT status FROM bookings WHERE id = ?",
                             (context.bookings[name],)).fetchone()
    assert row["status"] == status, row["status"]


def _driver_phone_seen_by(context, name):
    rows = services.my_bookings(context.db, context.users[name])
    return rows[0]["driver_phone"]


def _passenger_phone_seen_by_driver(context, name):
    rows = services.ride_bookings(context.db, context.ride_id, _driver(context))
    return next(r["phone"] for r in rows if r["passenger_id"] == context.users[name])


@then('"{name}" cannot see the driver\'s phone number')
def step_cannot_see_driver_phone(context, name):
    assert _driver_phone_seen_by(context, name) is None


@then('"{name}" can see the driver\'s phone number')
def step_can_see_driver_phone(context, name):
    assert _driver_phone_seen_by(context, name) == DRIVER_PHONE


@then('the driver cannot see the phone number of "{name}"')
def step_driver_cannot_see(context, name):
    assert _passenger_phone_seen_by_driver(context, name) is None


@then('the driver can see the phone number of "{name}"')
def step_driver_can_see(context, name):
    assert _passenger_phone_seen_by_driver(context, name) == SARA_PHONE


@then("the driver has {count:d} unread notifications")
def step_driver_unread(context, count):
    assert services.unread_count(context.db, _driver(context)) == count


@then('"{name}" has {count:d} unread notification')
def step_user_unread(context, name, count):
    assert services.unread_count(context.db, context.users[name]) == count
