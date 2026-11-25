Feature: Coach memory
  As a user
  I want the coach to remember what I told it and let me correct it
  So that I never repeat myself and stay in control

  @AC-500 @N-08 @poc @deterministic
  Scenario: A durable fact is proposed for memory
    When the athlete writes "I prefer long runs on Saturday"
    Then the coach proposes to remember the preference "long run on Saturday"
    And nothing is stored without being visible to the athlete

  @AC-501 @N-08 @poc @deterministic
  Scenario: The athlete can view and correct memory
    Given the memory contains "water-polo on Monday and Thursday"
    When the athlete writes "Le water-polo passe au mardi et jeudi"
    And the athlete accepts the change the coach proposed
    Then the memory contains "water-polo on Tuesday and Thursday"
    And the next plan uses the corrected days

  @AC-502 @N-08 @poc @evaluated
  Scenario: Known facts are not asked again
    Given the memory contains the athlete's health notes
    When the coach plans the next week
    Then the coach does not ask again for information already in memory

  @AC-503 @N-08 @poc @deterministic
  Scenario: The athlete removes a fact recorded by mistake
    Given today is Thursday 26 November 2026
    When the athlete writes "Hier home trainer : RPE modéré + natation : RPE modéré + water-polo 30 min RPE élevé"
    And the athlete removes the water-polo session the coach recorded from it
    Then the coach lists only the indoor_cycling and swimming sessions of Wednesday 25 November 2026
    And the message is kept in the conversation
    And the removed session is kept apart, so the athlete can find it again
