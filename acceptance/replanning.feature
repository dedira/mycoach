Feature: Replanning when life changes
  As an athlete with a variable schedule
  I want to tell the coach what changed in one message
  So that I get a coherent new week without planning it myself

  A new version of the week proposed by the coach becomes the plan at once, with the days
  it changed and why; earlier versions stay stored, so a change can be undone (ADR 0018,
  which deprecates AC-113 and AC-114). The days already past, and today once a session is
  done, stay as they were. The coach plans the rest of the week again by itself when a
  change departs from the plan: a day said unavailable that holds a session, a session
  the plan does not hold, an effort outside the planned band, a memory change after
  which the plan breaks a rule, or a profile section the plan is built from saved (ADR 0022). Which evening out lightens the next day comes from a rule still
  to write (Q-26): the scenarios that depend on it stay draft until then.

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

  @AC-105 @N-03 @N-07 @J-02 @draft @deterministic
  Scenario: An evening out announced makes tomorrow's flexible hard session easy
    Given a flexible hard session is planned tomorrow morning
    When the athlete writes "afterwork arrosé ce soir, on rentre vers 2h"
    Then an evening out with alcohol is recorded for today, with a bedtime of 02:00
    And the coach proposes to make tomorrow's session easy, with the reason

  @AC-106 @N-03 @N-07 @J-02 @draft @deterministic
  Scenario: An evening out announced moves tomorrow's key session later in the week
    Given a key hard session is planned tomorrow morning
    And a later day of the week is available and allowed by the rules
    When the athlete writes "afterwork arrosé ce soir, on rentre vers 2h"
    Then the coach proposes to move the key session to that later day, with the reason

  @AC-119 @N-03 @N-07 @J-02 @draft @deterministic
  Scenario: An evening out announced with no later day for the key session makes it easy
    Given a key hard session is planned tomorrow morning
    And no later day of the week is available and allowed by the rules
    When the athlete writes "afterwork arrosé ce soir, on rentre vers 2h"
    Then the coach proposes to make tomorrow's session easy
    And the proposal says the key session is dropped this week

  @AC-107 @N-03 @N-07 @J-02 @draft @deterministic
  Scenario: An evening out reported afterwards lightens today
    Given a hard session is planned today
    When the athlete writes "grosse soirée arrosée hier, couché à 3h"
    Then an evening out with alcohol is recorded for yesterday, with a bedtime of 03:00
    And the coach proposes an easy session or rest today instead of the hard session

  @AC-108 @N-07 @poc @deterministic
  Scenario: An evening out with no hard session at stake changes nothing
    Given an easy session or rest is planned tomorrow
    When the athlete writes "soirée ce soir"
    Then an evening out is recorded for today, with alcohol and bedtime unknown
    And the coach asks nothing more
    And no new version of the week is proposed

  @AC-109 @N-07 @N-12 @poc @evaluated
  Scenario: The coach does not moralise about evenings out
    When the athlete announces or reports an evening out with alcohol
    Then the coach's message is factual, supportive and focused on adapting the training
    And it gives no advice about drinking

  @AC-110 @N-07 @N-08 @poc @deterministic
  Scenario: An evening out is never remembered as a habit
    Given a flexible hard session is planned tomorrow morning
    When the athlete writes "afterwork arrosé ce soir, on rentre vers 2h"
    Then nothing is proposed to remember

  @AC-120 @N-07 @draft @deterministic
  Scenario: The words of an evening out never reach the planning model
    Given a flexible hard session is planned tomorrow morning
    When the athlete writes "afterwork arrosé ce soir, on rentre vers 2h"
    Then the coach proposes a new version of the week
    And the text of the message is not part of the request that produced it

  @AC-111 @N-03 @N-07 @J-02 @poc @deterministic
  Scenario: A new input during the week replans only the days to come
    Given the week's plan is stored and today is its Wednesday
    And a hard session is planned on Thursday
    When the athlete writes "je ne peux pas m'entraîner jeudi"
    Then the coach proposes a new version of the week
    And in it, the days before today and any session already done today are unchanged

  @AC-112 @N-02 @N-03 @poc @deterministic
  Scenario: What is already done this week counts in the new version
    Given the hard-session cap is 3 in 7 days
    And the running history makes the weekly running volume rule allow 30 km this week
    And 2 hard sessions and 24 km of running are done on Monday and Tuesday
    When the coach replans the rest of the week on Wednesday
    Then the new version holds at most 1 hard session from Wednesday to Sunday
    And its running distance from Wednesday to Sunday stays within 6 km

  @AC-113 @N-03 @N-12 @deprecated @deterministic
  Scenario: The athlete accepts a new version before it replaces the plan
    When the coach proposes a new version of a week that already has a plan
    Then the athlete sees what changes from the current version, day by day, with the reason
    And the plan changes only once the athlete accepts it
    And both versions are kept, the accepted one with the coach as author

  @AC-114 @N-03 @N-12 @deprecated @deterministic
  Scenario: A declined new version leaves the plan as it was
    Given the coach proposed a new version of the week
    When the athlete declines it
    Then the current version stays the plan
    And the declined version is kept with the decision

  @AC-115 @N-11 @poc @deterministic
  Scenario: Safety reductions apply without waiting for an acceptance
    Given conservative mode applies after reported pain
    When the coach replans the rest of the week
    Then the reduced version becomes the plan without an acceptance, with the coach as author
    And the athlete is not offered to decline it

  @AC-116 @N-03 @N-07 @poc @deterministic
  Scenario: An effort rated within the planned band does not replan the week
    Given the week's plan holds a zone 3 ride yesterday
    When the athlete writes "RPE 5 pour le vélo d'hier"
    Then the effort is recorded
    And the week is not planned again

  @AC-117 @N-03 @N-06 @poc @deterministic
  Scenario: An activity that was not planned, imported during the week, replans the days to come
    Given the week's plan is stored and today is its Wednesday
    And a mountain bike ride the plan does not hold is on the activity platform for Tuesday
    When the athlete fetches their activities
    Then the coach plans the rest of the week again by itself
    And the new version passes every rule, the ride counted among the days past

  @AC-118 @N-03 @poc @deterministic
  Scenario: A new input with no plan for the week proposes none
    Given no plan is stored for the current week
    When the athlete writes "je ne peux pas m'entraîner jeudi"
    Then the day is recorded as unavailable
    And no new version is proposed, and the coach says the week has no plan yet

  @AC-121 @N-02 @N-03 @J-02 @poc @deterministic
  Scenario: The athlete asks the coach to replan the rest of the week
    Given the week's plan is stored and today is its Wednesday
    And a run is reported on Monday and the athlete said they cannot train on Saturday
    When the athlete asks the coach to replan this week
    Then the new version is the plan at once, with the coach as author
    And in it, Monday and Tuesday are unchanged
    And no coached session is planned on Saturday
    And the days whose sessions changed are listed, with the coach's reason

  @AC-122 @N-03 @N-12 @J-02 @poc @deterministic
  Scenario: The athlete restores the previous version of the week
    Given the coach planned the rest of the week again by itself
    When the athlete restores the previous version
    Then it is the plan again for the days to come, with the athlete as author
    And the days already past stay as they are
    And the same restore sent again is answered with it, nothing more stored
    And a restore naming an older version than the one replaced is refused

  @AC-123 @N-03 @N-12 @poc @deterministic
  Scenario: A version the coach makes while the athlete restores one is not stored
    Given the week's plan is stored twice and today is its Wednesday
    And a run is reported on Monday and the athlete said they cannot train on Saturday
    And while the coach replans, the athlete restores the previous version
    When the athlete asks the coach to replan this week
    Then the coach's new version is not stored, and the athlete is told why
    And the version the athlete restored stays the plan

  @AC-124 @N-03 @N-12 @poc @deterministic
  Scenario: A departure that came during a restore replans the restored week
    Given the week's plan is stored twice, the second without Saturday's sessions, and today is its Wednesday
    And while the athlete's message saying they cannot train on Saturday is processed, the athlete restores the previous version, which holds Saturday's sessions
    When the message is processed
    Then the coach plans the rest of the week again by itself, over the restored version
    And the coach's version is planned with Saturday unavailable, so it holds no session on Saturday

  @AC-125 @N-03 @N-06 @poc @deterministic
  Scenario: Saving the performance references replans the rest of the week
    Given the week's plan is stored and today is its Wednesday
    When the athlete saves a new threshold power from the Performance section
    Then the coach plans the rest of the week again by itself
