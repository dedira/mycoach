Feature: The athlete's profile
  What the coach reads about the athlete, shown by section on a page of its own (ADR 0027).

  @AC-1100 @N-08 @N-12 @poc @deterministic
  Scenario: The profile page opens from the header and shows every section
    Given the athlete's profile, performance references, races and constraints are stored
    When the athlete taps Profile in the header
    Then the profile page shows the sections Profile, Morphology, Performance, Training zones, Goals, Constraints and availability, Health, and Interaction preferences, in that order
    And each section shows the values the coach reads

  @AC-1101 @N-06 @N-12 @poc @deterministic
  Scenario: A missing value is said missing, never guessed
    Given the athlete gave no resting heart rate
    When the athlete opens the profile page
    Then the Performance section says the resting heart rate is missing and what it is used for
    And no value is shown in its place

  @AC-1102 @N-12 @poc @deterministic
  Scenario: A stored file that cannot be read is said, and the other sections still show
    Given the races file is not valid
    When the athlete opens the profile page
    Then the Goals section says the races could not be read, naming the file
    And the other sections show their values
