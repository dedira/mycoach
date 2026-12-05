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
    And the week states its axis: the energy system it works, general or for one sport, with a summary

  @AC-1001 @N-01 @N-03 @N-08 @poc @deterministic
  Scenario: A week proposed while the athlete changes an input is checked again before it is stored
    Given the athlete asked the coach for next week's plan
    And the proposed week has its Monday sessions in one part of the day
    And while the coach works, the athlete accepts a memory change: on Monday, only that part of the day is free
    When the proposal ends
    Then the week is stored, checked against the memory as it is now
    And the athlete is told that their memory changed while the week was proposed
    And the model was asked once

  @AC-1002 @N-01 @N-03 @N-08 @poc @deterministic
  Scenario: A week that breaks a rule after a change made meanwhile is not stored
    Given the athlete asked the coach for next week's plan
    And while the coach works, the athlete says they cannot train on Saturday of next week
    And the proposed week has a run on that Saturday
    When the proposal ends
    Then no week is stored
    And the athlete sees that the run is planned on a day they said they cannot train
    And the athlete is told that their recorded facts changed while the week was proposed, so they can ask again
    And the model was asked once

  @AC-1003 @N-01 @poc @deterministic
  Scenario: A week that starts before its proposal ends is not stored
    Given the athlete asked the coach for next week's plan
    And the coach is still working when that week starts
    When the proposal ends
    Then no week is stored
    And the athlete is told that the week started while it was proposed, so they can ask again
    And the model was asked once
