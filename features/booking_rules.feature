Feature: Booking rules
  The three key rules of the Commuter Carpool Board.

  Background:
    Given a driver "Ahmed" has offered a ride from "Nasr City" with 1 free seat
    And "Sara" is registered as a passenger
    And "Omar" is registered as a passenger

  Scenario: A driver cannot book their own ride
    When "Ahmed" requests a seat on the ride
    Then the action is rejected with "own ride"

  Scenario: Free seats never drop below zero
    Given "Sara" has requested a seat on the ride
    And "Omar" has requested a seat on the ride
    When the driver confirms the booking of "Sara"
    And the driver confirms the booking of "Omar"
    Then the action is rejected with "No free seats"
    And the ride has 0 free seats
    And the booking of "Omar" is "pending"

  Scenario: A full ride cannot be requested
    Given "Sara" has requested a seat on the ride
    And the driver confirms the booking of "Sara"
    When "Omar" requests a seat on the ride
    Then the action is rejected with "full"

  Scenario: Phone numbers are hidden until the booking is confirmed
    Given "Sara" has requested a seat on the ride
    Then "Sara" cannot see the driver's phone number
    And the driver cannot see the phone number of "Sara"
    When the driver confirms the booking of "Sara"
    Then "Sara" can see the driver's phone number
    And the driver can see the phone number of "Sara"
