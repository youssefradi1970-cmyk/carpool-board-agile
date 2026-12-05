Feature: Accounts
  As a commuter I want to register and log in
  so that I can offer or book rides under my own identity.

  Scenario: Successful registration
    When "Sara" registers as a passenger with email "sara@campus.test"
    Then the registration succeeds
    And "sara@campus.test" can log in with the right password

  Scenario: Duplicate email is rejected
    Given "Sara" is registered as a passenger with email "sara@campus.test"
    When "Sarah" registers as a passenger with email "sara@campus.test"
    Then the action is rejected with "already registered"
