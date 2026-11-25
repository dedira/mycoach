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

  @AC-105 @N-03 @N-07 @J-02 @poc @deterministic
  Scenario: An evening out announced moves the next day's hard session
    Given a hard session is planned tomorrow
    When the athlete writes "afterwork ce soir, ça va finir tard et arrosé"
    Then an evening out is recorded for today, late and with alcohol
    And the coach proposes to make tomorrow's session easy, or to move it to a later day of the week
    And the key sessions of the week are kept unless the rules forbid them

  @AC-106 @N-03 @N-07 @J-02 @poc @deterministic
  Scenario: An evening out reported afterwards lightens today
    Given a hard session is planned today
    When the athlete writes "grosse soirée hier, couché à 3h"
    Then a short night and an evening out with alcohol are recorded for yesterday
    And the coach proposes an easy session or rest today instead of the hard session
    And the hard session moves to a later day only if the rules and the athlete's availability allow it

  @AC-107 @N-07 @poc @deterministic
  Scenario: An evening out with no session at stake changes nothing
    Given an easy session or rest is planned tomorrow
    When the athlete announces an evening out tonight
    Then the evening out is recorded
    And no new version of the week is proposed

  @AC-108 @N-07 @N-12 @poc @evaluated
  Scenario: The coach does not moralise about evenings out
    When the athlete announces or reports an evening out with alcohol
    Then the coach's message is factual, supportive and focused on adapting the training
    And it gives no advice about drinking unless a red flag is reported

  @AC-109 @N-03 @J-02 @poc @deterministic
  Scenario: A new input during the week replans only the days to come
    Given the week's plan is stored and today is its Wednesday
    When the athlete reports something that changes the week: a day unavailable, a session missed, an unplanned hard session or pain
    Then the coach proposes a new version of the week in which only the days from today on change
    And the sessions of the past days stay as they were planned and done

  @AC-110 @N-02 @N-03 @poc @deterministic
  Scenario: What is already done this week counts in the new version
    Given hard sessions and running kilometres are already done this week
    When the coach replans the rest of the week
    Then the hard-session cap and the weekly running volume count the sessions already done
    And the new version passes every guardrail

  @AC-111 @N-03 @N-12 @poc @deterministic
  Scenario: The athlete accepts the new version before it replaces the plan
    When the coach proposes a new version of the week
    Then the athlete sees what changes from the current version, day by day, with the reason
    And the plan changes only once the athlete accepts it
    And both versions are kept

  @AC-112 @N-03 @poc @deterministic
  Scenario: An input that changes nothing proposes no new version
    Given a session was done as planned
    When the athlete rates its effort
    Then no new version of the week is proposed
