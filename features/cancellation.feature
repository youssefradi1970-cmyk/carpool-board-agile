Feature: Cancelling
  Passengers and drivers can cancel, and everyone affected is told.

  Background:
    Given a driver "Ahmed" has offered a ride from "Maadi" with 2 free seats
    And "Sara" is registered as a passenger

  Scenario: Cancelling a confirmed booking frees the seat
    Given "Sara" has requested a seat on the ride
    And the driver confirms the booking of "Sara"
    When "Sara" cancels her booking
    Then the booking of "Sara" is "cancelled"
    And the ride has 2 free seats
    And the driver has 2 unread notifications

  Scenario: Cancelling a ride cancels its bookings and notifies passengers
    Given "Sara" has requested a seat on the ride
    When the driver cancels the ride
    Then the booking of "Sara" is "cancelled"
    And "Sara" has 1 unread notification
    And searching for rides in "Maadi" finds nothing
