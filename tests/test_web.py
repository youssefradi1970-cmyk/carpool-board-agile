"""Tests for the web pages (Flask test client, temporary database)."""
import os
import tempfile
import unittest
from datetime import datetime, timedelta

from carpool import create_app


def future(days=1, hour=8):
    day = datetime.now() + timedelta(days=days)
    return day.replace(hour=hour, minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")


class WebTestCase(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        self.app = create_app({"TESTING": True, "DATABASE": self.path, "CSRF_ENABLED": False})

    def tearDown(self):
        os.remove(self.path)

    def client_for(self, role, name, email, phone):
        client = self.app.test_client()
        client.post("/register", data={"name": name, "email": email, "phone": phone,
                                       "password": "secret1", "role": role})
        client.post("/login", data={"email": email, "password": "secret1"})
        return client

    def make_driver_and_ride(self, seats=2):
        driver = self.client_for("driver", "Ahmed", "ahmed@campus.test", "01011111111")
        driver.post("/rides/new", data={"area": "Nasr City", "departure_time": future(),
                                        "seats": seats})
        return driver


class AccountPageTests(WebTestCase):
    def test_register_login_and_dashboard(self):
        client = self.app.test_client()
        reply = client.post("/register", data={"name": "Sara", "email": "sara@campus.test",
                                               "phone": "01033333333", "password": "secret1",
                                               "role": "passenger"}, follow_redirects=True)
        self.assertIn(b"Account created", reply.data)
        reply = client.post("/login", data={"email": "sara@campus.test", "password": "secret1"},
                            follow_redirects=True)
        self.assertIn(b"Hello, Sara", reply.data)

    def test_register_validation_messages(self):
        reply = self.app.test_client().post("/register", data={})
        self.assertEqual(reply.status_code, 400)
        self.assertIn(b"Name is required", reply.data)

    def test_login_error_does_not_reveal_which_field_was_wrong(self):
        reply = self.app.test_client().post("/login", data={"email": "x@y.test", "password": "no"})
        self.assertEqual(reply.status_code, 401)
        self.assertIn(b"Invalid email or password", reply.data)

    def test_pages_require_login(self):
        reply = self.app.test_client().get("/search")
        self.assertEqual(reply.status_code, 302)
        self.assertIn("/login", reply.headers["Location"])

    def test_csrf_is_enforced_when_enabled(self):
        app = create_app({"TESTING": True, "DATABASE": self.path, "CSRF_ENABLED": True})
        reply = app.test_client().post("/login", data={"email": "a@b.test", "password": "x"})
        self.assertEqual(reply.status_code, 400)


class RideFlowTests(WebTestCase):
    def test_full_journey_phone_privacy(self):
        driver = self.make_driver_and_ride()
        passenger = self.client_for("passenger", "Sara", "sara@campus.test", "01033333333")

        found = passenger.get("/search?area=nasr")
        self.assertIn(b"Nasr City", found.data)

        detail = passenger.get("/rides/1")
        self.assertNotIn(b"01011111111", detail.data)
        reply = passenger.post("/rides/1/book", follow_redirects=True)
        self.assertIn(b"Seat requested", reply.data)
        self.assertNotIn(b"01011111111", reply.data)

        drivers_view = driver.get("/rides/1")
        self.assertIn(b"needs your action", drivers_view.data)
        self.assertNotIn(b"01033333333", drivers_view.data)

        driver.post("/bookings/1/confirm")
        self.assertIn(b"01033333333", driver.get("/rides/1").data)
        self.assertIn(b"01011111111", passenger.get("/rides/1").data)
        self.assertIn(b"01011111111", passenger.get("/bookings/mine").data)

    def test_driver_cannot_book_own_ride(self):
        driver = self.make_driver_and_ride()
        reply = driver.post("/rides/1/book", follow_redirects=True)
        self.assertIn(b"cannot book your own ride", reply.data)

    def test_offer_ride_validation(self):
        driver = self.client_for("driver", "Ahmed", "ahmed@campus.test", "01011111111")
        reply = driver.post("/rides/new", data={"area": "", "departure_time": "", "seats": ""})
        self.assertEqual(reply.status_code, 400)
        self.assertIn(b"Area is required", reply.data)

    def test_passenger_cannot_open_offer_page(self):
        passenger = self.client_for("passenger", "Sara", "sara@campus.test", "01033333333")
        self.assertEqual(passenger.get("/rides/new").status_code, 403)

    def test_unread_counter_and_notifications_page(self):
        driver = self.make_driver_and_ride()
        passenger = self.client_for("passenger", "Sara", "sara@campus.test", "01033333333")
        passenger.post("/rides/1/book")
        self.assertIn(b'id="unread-count"', driver.get("/dashboard").data)
        page = driver.get("/notifications")
        self.assertIn(b"Sara requested a seat", page.data)
        self.assertNotIn(b'id="unread-count"', driver.get("/dashboard").data)

    def test_cancel_ride_removes_it_from_search(self):
        driver = self.make_driver_and_ride()
        passenger = self.client_for("passenger", "Sara", "sara@campus.test", "01033333333")
        passenger.post("/rides/1/book")
        driver.post("/rides/1/cancel")
        self.assertIn(b"No rides found", passenger.get("/search").data)
        self.assertIn(b"cancelled", passenger.get("/bookings/mine").data)

    def test_empty_my_bookings(self):
        passenger = self.client_for("passenger", "Sara", "sara@campus.test", "01033333333")
        self.assertIn(b"no bookings yet", passenger.get("/bookings/mine").data)


class ModerationPageTests(WebTestCase):
    def admin_client(self):
        client = self.app.test_client()
        client.post("/login", data={"email": "admin@campus.test", "password": "admin123"})
        return client

    def test_non_admin_is_denied(self):
        passenger = self.client_for("passenger", "Sara", "sara@campus.test", "01033333333")
        self.assertEqual(passenger.get("/admin/rides").status_code, 403)

    def test_admin_removes_ride(self):
        self.make_driver_and_ride()
        admin = self.admin_client()
        self.assertIn(b"Nasr City", admin.get("/admin/rides").data)
        reply = admin.post("/admin/rides/1/remove", follow_redirects=True)
        self.assertIn(b"Ride removed", reply.data)
        self.assertIn(b"removed", admin.get("/admin/rides").data)


if __name__ == "__main__":
    unittest.main()
