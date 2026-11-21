Feature: Weekly review
  As an athlete
  I want a summary of my week and a proposal for the next one
  So that I know where I stand in one short exchange

  @AC-600 @N-09 @N-10 @J-06 @poc @deterministic
  Scenario: The weekly review is available on Sunday evening
    Given it is Sunday after 18:00 in the athlete's time zone
    When the athlete opens the app
    Then the coach shows the weekly review

  @AC-601 @N-10 @J-06 @poc @deterministic
  Scenario: The review compares done and planned
    When the weekly review is produced
    Then it shows planned versus completed sessions and load
    And it shows the trend of the load over the last 4 weeks
    And it shows the distance to each target race in weeks

  @AC-602 @N-03 @J-06 @poc @deterministic
  Scenario: Next week asks for known constraints first
    When the weekly review is produced
    Then the coach asks for availability, matches and travel for next week before finalising it

  @AC-603 @N-12 @J-06 @poc @evaluated
  Scenario: The review is concise and actionable
    When the weekly review is produced
    Then it highlights at most three points and one focus for next week
