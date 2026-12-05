Feature: Searching for rides
  As a passenger I want to search rides by area and time.

  Scenario: Results match the area and are ordered by departure time
    Given a driver "Ahmed" has offered a ride from "Nasr City" with 2 free seats
    And "Ahmed" has also offered a ride from "Nasr City" at "2030-01-02T07:00"
    And "Ahmed" has also offered a ride from "Maadi" at "2030-01-02T06:00"
    When searching for rides in "Nasr City"
    Then 2 rides are found
    And the first ride departs at "2030-01-02T07:00"
