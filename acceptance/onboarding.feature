Feature: Onboarding and first plan
  As an advanced athlete preparing two trail races
  I want the coach to understand my situation and propose a season plan
  So that I start training with a plan I trust

  @AC-001 @N-01 @N-08 @J-01 @poc @deterministic
  Scenario: The coach summarises its understanding before planning
    Given the athlete has an activity history of at least 8 weeks
    And the athlete has declared goals, constraints and health notes
    When the coach has read the activity history
    Then the coach presents a summary of current volume, intensity distribution and risk areas
    And the coach asks the athlete to confirm or correct it
    And no plan is activated before the athlete confirms

  @AC-002 @N-01 @J-01 @poc @deterministic
  Scenario: The season plan covers both target races
    Given the goals are "trail 43 km on 2030-04-07" and "trail 58 km on 2030-06-30" with equal priority
    When the season is outlined around the target races
    Then the plan contains a taper ending on 2030-04-07
    And the plan contains a recovery phase after 2030-04-07
    And the plan contains a taper ending on 2030-06-30

  @AC-003 @N-04 @J-01 @poc @deterministic
  Scenario: Fixed commitments are present in the first week
    Given the athlete has an activity history of at least 8 weeks
    And water-polo practices are declared on two weekdays
    When the coach proposes the first week
    Then both water-polo practices appear at their declared times
    And they are marked as fixed commitments

  @AC-004 @N-12 @J-01 @poc @evaluated
  Scenario: The first plan is credible and explained
    Given the athlete has an activity history of at least 8 weeks
    When the coach proposes the season plan
    Then each phase states its purpose
    And the rationale uses training concepts appropriate for an advanced athlete

  @AC-005 @N-21 @J-01 @poc @deterministic
  Scenario: Injury prevention is part of the plan
    Given the athlete has an activity history of at least 8 weeks
    And the health notes list an ankle prone to sprains and an Achilles tendon with past tendinopathy
    When the coach proposes the first week
    Then the week contains at least one strength or mobility session targeting these areas
