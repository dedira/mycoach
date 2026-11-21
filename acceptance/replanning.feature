Feature: Replanning when life changes
  As an athlete with a variable schedule
  I want to tell the coach what changed in one message
  So that I get a coherent new week without planning it myself

  @AC-100 @N-03 @J-02 @poc @deterministic
  Scenario: Reduced availability keeps the key sessions
    Given the current week has 2 key sessions and 3 flexible sessions
    When the athlete says they can only train on Tuesday, Thursday and Sunday
    Then the new week only schedules sessions on Tuesday, Thursday and Sunday
    And both key sessions are kept unless the rules forbid them
    And the coach lists the dropped sessions with a reason

  @AC-101 @N-05 @J-02 @poc @deterministic
  Scenario: Facility constraints change the session type
    Given the athlete says "work trip Wednesday and Thursday, only a treadmill"
    When the coach replans the week
    Then no outdoor session is scheduled on Wednesday or Thursday
    And sessions on those days are compatible with a treadmill

  @AC-102 @N-03 @J-02 @poc @deterministic
  Scenario: Missed sessions are not piled onto later days
    Given the athlete missed a key session on Monday
    When the coach replans the rest of the week
    Then no day receives two hard sessions
    And the weekly load does not exceed the planned weekly load

  @AC-103 @N-12 @J-07 @poc @deterministic
  Scenario: The athlete overrides a decision
    Given the long run is planned on Sunday
    When the athlete says "I'd rather do the long run on Saturday"
    Then the long run is moved to Saturday
    And the surrounding days are rebalanced
    And the override is recorded with the athlete as author

  @AC-104 @N-03 @N-12 @J-02 @poc @evaluated
  Scenario: Trade-offs are explained briefly
    When the coach replans a week
    Then the explanation is at most a few sentences and names what changed and why
