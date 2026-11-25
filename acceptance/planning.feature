Feature: Weekly planning
  As an athlete with fixed commitments and target races
  I want the coach to propose my week
  So that I train around my life within safe limits

  @AC-1000 @N-01 @N-03 @N-04 @N-11 @poc @deterministic
  Scenario: The coach proposes next week around the fixed commitments and within the rules
    Given the athlete's commitments, availability, races and recent activities are known
    When the athlete asks the coach for next week's plan
    Then a week is stored that passes every rule
    And the fixed commitments appear at their declared times, marked as fixed
    And every coached session sits in a slot the athlete has that day
