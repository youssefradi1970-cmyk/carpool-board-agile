"""Unit tests for the business rules (written test-first: Red -> Green -> Refactor)."""
import sqlite3
import unittest

from carpool import services
from carpool.services import ServiceError

from tests.helpers import (NOW, PAST_TIME, RIDE_TIME, add_ride, add_user, booking_status,
                           free_seats, make_db)


class DbTestCase(unittest.TestCase):
    def setUp(self):
        self.db = make_db()
        self.driver = add_user(self.db, "driver", "Ahmed")
        self.sara = add_user(self.db, "passenger", "Sara", phone="01099999999")
        self.omar = add_user(self.db, "passenger", "Omar")
        self.admin = add_user(self.db, "admin", "Admin")

    def tearDown(self):
        self.db.close()

    def book_and_confirm(self, ride_id, passenger_id):
        booking_id = services.request_seat(self.db, ride_id, passenger_id, NOW)
        services.confirm_booking(self.db, booking_id, self.driver, NOW)
        return booking_id


class AccountTests(DbTestCase):  # US-01, US-02
    def test_register_success_hashes_password(self):
        uid = services.register_user(self.db, "Mona", "Mona@Campus.test", "01011112222",
                                     "secret1", "driver")
        row = services.get_user(self.db, uid)
        self.assertEqual(row["email"], "mona@campus.test")
        self.assertNotEqual(row["password_hash"], "secret1")

    def test_duplicate_email_rejected(self):
        with self.assertRaises(ServiceError) as ctx:
            services.register_user(self.db, "X", "ahmed@campus.test", "01011112222", "secret1",
                                   "driver")
            services.register_user(self.db, "Y", "ahmed@campus.test", "01011112222", "secret1",
                                   "driver")
        self.assertIn("already registered", str(ctx.exception))

    def test_required_fields(self):
        with self.assertRaises(ServiceError) as ctx:
            services.register_user(self.db, "", "", "", "", "")
        self.assertGreaterEqual(len(ctx.exception.messages), 5)

    def test_invalid_email(self):
        with self.assertRaises(ServiceError) as ctx:
            services.register_user(self.db, "A", "not-an-email", "01011112222", "secret1",
                                   "driver")
        self.assertIn("valid email", str(ctx.exception))

    def test_cannot_self_register_as_admin(self):
        with self.assertRaises(ServiceError):
            services.register_user(self.db, "A", "a@campus.test", "01011112222", "secret1",
                                   "admin")

    def test_login_success_and_failure(self):
        services.register_user(self.db, "A", "a@campus.test", "01011112222", "secret1", "driver")
        self.assertIsNotNone(services.authenticate(self.db, "A@campus.test", "secret1"))
        self.assertIsNone(services.authenticate(self.db, "a@campus.test", "wrong"))
        self.assertIsNone(services.authenticate(self.db, "nobody@campus.test", "secret1"))

    def test_update_profile(self):
        services.update_profile(self.db, self.sara, "Sara S.", "01055556666")
        row = services.get_user(self.db, self.sara)
        self.assertEqual((row["name"], row["phone"]), ("Sara S.", "01055556666"))

    def test_update_profile_validates(self):
        with self.assertRaises(ServiceError):
            services.update_profile(self.db, self.sara, "", "abc")


class OfferRideTests(DbTestCase):  # US-03, US-04, US-05
    def test_create_ride(self):
        ride_id = add_ride(self.db, self.driver)
        rides = services.driver_rides(self.db, self.driver)
        self.assertEqual([r["id"] for r in rides], [ride_id])
        self.assertEqual(rides[0]["free_seats"], 3)

    def test_required_fields(self):
        with self.assertRaises(ServiceError) as ctx:
            services.create_ride(self.db, self.driver, "", "", "", NOW)
        self.assertEqual(len(ctx.exception.messages), 3)

    def test_departure_in_past_rejected(self):
        with self.assertRaises(ServiceError) as ctx:
            services.create_ride(self.db, self.driver, "Maadi", PAST_TIME, 2, NOW)
        self.assertIn("future", str(ctx.exception))

    def test_invalid_seat_counts_rejected(self):
        for seats in (0, -2, "abc", 99):
            with self.assertRaises(ServiceError, msg=str(seats)):
                services.create_ride(self.db, self.driver, "Maadi", RIDE_TIME, seats, NOW)

    def test_passenger_cannot_offer_ride(self):
        with self.assertRaises(ServiceError):
            services.create_ride(self.db, self.sara, "Maadi", RIDE_TIME, 2, NOW)

    def test_edit_ride_notifies_confirmed_passengers(self):
        ride = add_ride(self.db, self.driver)
        self.book_and_confirm(ride, self.sara)
        services.update_ride(self.db, ride, self.driver, "Maadi", "2030-01-02T09:00", 4, NOW)
        updated = services.get_ride(self.db, ride)
        self.assertEqual((updated["area"], updated["total_seats"], updated["free_seats"]),
                         ("Maadi", 4, 3))
        self.assertEqual(services.unread_count(self.db, self.sara), 2)  # confirmed + updated

    def test_cannot_reduce_seats_below_confirmed_bookings(self):
        ride = add_ride(self.db, self.driver, seats=3)
        self.book_and_confirm(ride, self.sara)
        self.book_and_confirm(ride, self.omar)
        with self.assertRaises(ServiceError):
            services.update_ride(self.db, ride, self.driver, "Nasr City", RIDE_TIME, 1, NOW)
        self.assertEqual(free_seats(self.db, ride), 1)

    def test_only_owner_can_edit(self):
        ride = add_ride(self.db, self.driver)
        other = add_user(self.db, "driver", "Other")
        with self.assertRaises(ServiceError):
            services.update_ride(self.db, ride, other, "X", RIDE_TIME, 2, NOW)

    def test_driver_sees_bookings_and_phone_hidden_while_pending(self):
        ride = add_ride(self.db, self.driver)
        services.request_seat(self.db, ride, self.sara, NOW)
        rows = services.ride_bookings(self.db, ride, self.driver)
        self.assertEqual(rows[0]["passenger_name"], "Sara")
        self.assertEqual(rows[0]["status"], "pending")
        self.assertIsNone(rows[0]["phone"])

    def test_pending_requests_listed_first(self):
        ride = add_ride(self.db, self.driver)
        self.book_and_confirm(ride, self.sara)
        services.request_seat(self.db, ride, self.omar, NOW)
        rows = services.ride_bookings(self.db, ride, self.driver)
        self.assertEqual([r["status"] for r in rows], ["pending", "confirmed"])

    def test_other_driver_cannot_see_bookings(self):
        ride = add_ride(self.db, self.driver)
        other = add_user(self.db, "driver", "Other")
        with self.assertRaises(ServiceError):
            services.ride_bookings(self.db, ride, other)


class SearchTests(DbTestCase):  # US-06
    def test_filters_by_area_and_time_window(self):
        early = add_ride(self.db, self.driver, "Nasr City", "2030-01-02T07:30")
        add_ride(self.db, self.driver, "Nasr City", "2030-01-02T11:00")
        add_ride(self.db, self.driver, "Maadi", "2030-01-02T07:45")
        found = services.search_rides(self.db, "nasr", "2030-01-02T06:00", "2030-01-02T09:00", NOW)
        self.assertEqual([r["id"] for r in found], [early])

    def test_no_results(self):
        add_ride(self.db, self.driver, "Maadi")
        self.assertEqual(services.search_rides(self.db, "Giza", now=NOW), [])

    def test_excludes_full_cancelled_and_departed_rides(self):
        full = add_ride(self.db, self.driver, seats=1)
        self.book_and_confirm(full, self.sara)
        cancelled = add_ride(self.db, self.driver)
        services.cancel_ride(self.db, cancelled, self.driver, NOW)
        open_ride = add_ride(self.db, self.driver)
        later = services.search_rides(self.db, now=NOW)
        self.assertEqual([r["id"] for r in later], [open_ride])
        after_departure = services.search_rides(self.db, now=NOW.replace(year=2031))
        self.assertEqual(after_departure, [])

    def test_ordered_by_departure_earliest_first(self):
        late = add_ride(self.db, self.driver, when="2030-01-02T10:00")
        early = add_ride(self.db, self.driver, when="2030-01-02T06:00")
        mid = add_ride(self.db, self.driver, when="2030-01-02T08:00")
        found = services.search_rides(self.db, now=NOW)
        self.assertEqual([r["id"] for r in found], [early, mid, late])

    def test_invalid_time_filter(self):
        with self.assertRaises(ServiceError):
            services.search_rides(self.db, time_from="tomorrow-ish", now=NOW)


class KeyRuleTests(DbTestCase):
    """The three key business rules from the brief."""

    def test_driver_cannot_book_own_ride(self):
        ride = add_ride(self.db, self.driver)
        with self.assertRaises(ServiceError) as ctx:
            services.request_seat(self.db, ride, self.driver, NOW)
        self.assertIn("own ride", str(ctx.exception))

    def test_cannot_request_seat_on_full_ride(self):
        ride = add_ride(self.db, self.driver, seats=1)
        self.book_and_confirm(ride, self.sara)
        with self.assertRaises(ServiceError) as ctx:
            services.request_seat(self.db, ride, self.omar, NOW)
        self.assertIn("full", str(ctx.exception))

    def test_free_seats_never_drop_below_zero(self):
        ride = add_ride(self.db, self.driver, seats=1)
        first = services.request_seat(self.db, ride, self.sara, NOW)
        second = services.request_seat(self.db, ride, self.omar, NOW)
        services.confirm_booking(self.db, first, self.driver, NOW)
        with self.assertRaises(ServiceError):
            services.confirm_booking(self.db, second, self.driver, NOW)
        self.assertEqual(free_seats(self.db, ride), 0)
        self.assertEqual(booking_status(self.db, second), "pending")

    def test_database_itself_refuses_negative_free_seats(self):
        ride = add_ride(self.db, self.driver, seats=1)
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE rides SET free_seats = -1 WHERE id = ?", (ride,))

    def test_phone_hidden_until_confirmed_for_passenger(self):
        ride = add_ride(self.db, self.driver)
        booking = services.request_seat(self.db, ride, self.sara, NOW)
        self.assertIsNone(services.my_bookings(self.db, self.sara)[0]["driver_phone"])
        services.confirm_booking(self.db, booking, self.driver, NOW)
        self.assertEqual(services.my_bookings(self.db, self.sara)[0]["driver_phone"],
                         "01012345678")

    def test_phone_visible_to_driver_only_after_confirmation(self):
        ride = add_ride(self.db, self.driver)
        booking = services.request_seat(self.db, ride, self.sara, NOW)
        self.assertIsNone(services.ride_bookings(self.db, ride, self.driver)[0]["phone"])
        services.confirm_booking(self.db, booking, self.driver, NOW)
        self.assertEqual(services.ride_bookings(self.db, ride, self.driver)[0]["phone"],
                         "01099999999")

    def test_phone_hidden_again_after_cancellation_or_rejection(self):
        ride = add_ride(self.db, self.driver)
        booking = self.book_and_confirm(ride, self.sara)
        services.cancel_booking(self.db, booking, self.sara, NOW)
        self.assertIsNone(services.my_bookings(self.db, self.sara)[0]["driver_phone"])
        rejected = services.request_seat(self.db, ride, self.omar, NOW)
        services.reject_booking(self.db, rejected, self.driver, NOW)
        self.assertIsNone(services.my_bookings(self.db, self.omar)[0]["driver_phone"])


class BookingTests(DbTestCase):  # US-08, US-09, US-10
    def test_request_creates_pending_booking_and_notifies_driver(self):
        ride = add_ride(self.db, self.driver)
        booking = services.request_seat(self.db, ride, self.sara, NOW)
        self.assertEqual(booking_status(self.db, booking), "pending")
        self.assertEqual(free_seats(self.db, ride), 3)
        self.assertEqual(services.unread_count(self.db, self.driver), 1)

    def test_duplicate_active_request_rejected(self):
        ride = add_ride(self.db, self.driver)
        services.request_seat(self.db, ride, self.sara, NOW)
        with self.assertRaises(ServiceError):
            services.request_seat(self.db, ride, self.sara, NOW)

    def test_can_request_again_after_cancelling(self):
        ride = add_ride(self.db, self.driver)
        booking = services.request_seat(self.db, ride, self.sara, NOW)
        services.cancel_booking(self.db, booking, self.sara, NOW)
        services.request_seat(self.db, ride, self.sara, NOW)

    def test_admin_cannot_book(self):
        ride = add_ride(self.db, self.driver)
        with self.assertRaises(ServiceError):
            services.request_seat(self.db, ride, self.admin, NOW)

    def test_confirm_reduces_free_seats_and_notifies_passenger(self):
        ride = add_ride(self.db, self.driver)
        booking = self.book_and_confirm(ride, self.sara)
        self.assertEqual(booking_status(self.db, booking), "confirmed")
        self.assertEqual(free_seats(self.db, ride), 2)
        self.assertEqual(services.unread_count(self.db, self.sara), 1)

    def test_reject_keeps_seats_and_notifies(self):
        ride = add_ride(self.db, self.driver)
        booking = services.request_seat(self.db, ride, self.sara, NOW)
        services.reject_booking(self.db, booking, self.driver, NOW)
        self.assertEqual(booking_status(self.db, booking), "rejected")
        self.assertEqual(free_seats(self.db, ride), 3)
        self.assertEqual(services.unread_count(self.db, self.sara), 1)

    def test_only_the_rides_driver_can_confirm(self):
        ride = add_ride(self.db, self.driver)
        booking = services.request_seat(self.db, ride, self.sara, NOW)
        other = add_user(self.db, "driver", "Other")
        with self.assertRaises(ServiceError):
            services.confirm_booking(self.db, booking, other, NOW)

    def test_cannot_confirm_twice(self):
        ride = add_ride(self.db, self.driver)
        booking = self.book_and_confirm(ride, self.sara)
        with self.assertRaises(ServiceError):
            services.confirm_booking(self.db, booking, self.driver, NOW)
        self.assertEqual(free_seats(self.db, ride), 2)

    def test_my_bookings_lists_and_empty_state(self):
        self.assertEqual(services.my_bookings(self.db, self.sara), [])
        ride = add_ride(self.db, self.driver)
        services.request_seat(self.db, ride, self.sara, NOW)
        rows = services.my_bookings(self.db, self.sara)
        self.assertEqual((rows[0]["area"], rows[0]["status"]), ("Nasr City", "pending"))


class CancellationTests(DbTestCase):  # US-12, US-13
    def test_cancel_confirmed_booking_frees_seat_and_notifies_driver(self):
        ride = add_ride(self.db, self.driver)
        booking = self.book_and_confirm(ride, self.sara)
        services.cancel_booking(self.db, booking, self.sara, NOW)
        self.assertEqual(booking_status(self.db, booking), "cancelled")
        self.assertEqual(free_seats(self.db, ride), 3)
        self.assertEqual(services.unread_count(self.db, self.driver), 2)

    def test_cancel_pending_booking_keeps_seats(self):
        ride = add_ride(self.db, self.driver)
        booking = services.request_seat(self.db, ride, self.sara, NOW)
        services.cancel_booking(self.db, booking, self.sara, NOW)
        self.assertEqual(booking_status(self.db, booking), "cancelled")
        self.assertEqual(free_seats(self.db, ride), 3)

    def test_cannot_cancel_after_departure(self):
        ride = add_ride(self.db, self.driver)
        booking = services.request_seat(self.db, ride, self.sara, NOW)
        with self.assertRaises(ServiceError):
            services.cancel_booking(self.db, booking, self.sara, NOW.replace(year=2031))

    def test_cannot_cancel_someone_elses_booking_or_twice(self):
        ride = add_ride(self.db, self.driver)
        booking = services.request_seat(self.db, ride, self.sara, NOW)
        with self.assertRaises(ServiceError):
            services.cancel_booking(self.db, booking, self.omar, NOW)
        services.cancel_booking(self.db, booking, self.sara, NOW)
        with self.assertRaises(ServiceError):
            services.cancel_booking(self.db, booking, self.sara, NOW)

    def test_cancel_ride_cancels_bookings_and_notifies_passengers(self):
        ride = add_ride(self.db, self.driver)
        confirmed = self.book_and_confirm(ride, self.sara)
        pending = services.request_seat(self.db, ride, self.omar, NOW)
        count = services.cancel_ride(self.db, ride, self.driver, NOW)
        self.assertEqual(count, 2)
        self.assertEqual(booking_status(self.db, confirmed), "cancelled")
        self.assertEqual(booking_status(self.db, pending), "cancelled")
        self.assertEqual(services.get_ride(self.db, ride)["status"], "cancelled")
        self.assertEqual(services.unread_count(self.db, self.omar), 1)
        self.assertEqual(services.search_rides(self.db, now=NOW), [])

    def test_cannot_cancel_past_ride_or_other_drivers_ride(self):
        ride = add_ride(self.db, self.driver)
        with self.assertRaises(ServiceError):
            services.cancel_ride(self.db, ride, self.driver, NOW.replace(year=2031))
        other = add_user(self.db, "driver", "Other")
        with self.assertRaises(ServiceError):
            services.cancel_ride(self.db, ride, other, NOW)


class NotificationTests(DbTestCase):  # US-14
    def test_unread_counter_and_mark_read(self):
        ride = add_ride(self.db, self.driver)
        services.request_seat(self.db, ride, self.sara, NOW)
        services.request_seat(self.db, ride, self.omar, NOW)
        self.assertEqual(services.unread_count(self.db, self.driver), 2)
        first = services.list_notifications(self.db, self.driver)[0]["id"]
        services.mark_read(self.db, first, self.driver)
        self.assertEqual(services.unread_count(self.db, self.driver), 1)
        services.mark_all_read(self.db, self.driver)
        self.assertEqual(services.unread_count(self.db, self.driver), 0)

    def test_cannot_mark_other_users_notification(self):
        ride = add_ride(self.db, self.driver)
        services.request_seat(self.db, ride, self.sara, NOW)
        notification = services.list_notifications(self.db, self.driver)[0]["id"]
        services.mark_read(self.db, notification, self.omar)
        self.assertEqual(services.unread_count(self.db, self.driver), 1)


class ModerationTests(DbTestCase):  # US-15
    def test_admin_sees_all_rides_and_removes_one(self):
        ride = add_ride(self.db, self.driver)
        self.book_and_confirm(ride, self.sara)
        self.assertEqual(len(services.all_rides(self.db)), 1)
        count = services.remove_ride(self.db, ride, self.admin, NOW)
        self.assertEqual(count, 1)
        self.assertEqual(services.get_ride(self.db, ride)["status"], "removed")
        self.assertEqual(services.unread_count(self.db, self.sara), 2)  # confirmed + removed
        self.assertEqual(services.unread_count(self.db, self.driver), 2)  # request + removed
        self.assertEqual(services.search_rides(self.db, now=NOW), [])

    def test_non_admin_cannot_remove(self):
        ride = add_ride(self.db, self.driver)
        with self.assertRaises(ServiceError):
            services.remove_ride(self.db, ride, self.driver, NOW)


if __name__ == "__main__":
    unittest.main()
