Feature: Reading activities from the activity source
  As an athlete who records everything on a watch
  I want the coach to read my activities by itself
  So that I never re-enter objective training data

  @AC-700 @N-06 @J-01 @poc @deterministic
  Scenario: Activities of a date window are fetched and stored locally
    Given the athlete is connected to the activity source
    When the athlete fetches activities from "2030-01-01" to "2030-01-04"
    Then every activity that started in that window is stored locally, with its raw payload
    And each activity shows its date, sport, duration, distance, elevation gain and average heart rate

  @AC-701 @N-06 @poc @deterministic
  Scenario: A missing measurement is reported, never guessed
    Given an activity recorded without heart rate
    When the activity is fetched
    Then its average heart rate is empty
    And the missing heart rate is counted in the missing measurements summary

  @AC-702 @N-06 @poc @deterministic
  Scenario: Fetching needs only the personal key
    Given the athlete configured a valid personal key for the activity source
    When the athlete fetches activities
    Then no password or one-time code is asked

  @AC-703 @N-06 @poc @deterministic
  Scenario: A source failure stops the fetch with a clear message
    Given the activity source rejects the personal key
    When the athlete fetches activities
    Then the fetch stops with an error naming the activity source and the failed step
    And no partial result is presented as complete

  @AC-704 @N-06 @draft @deterministic
  Scenario: Activity files can be downloaded for the fallback path
    When the athlete fetches activities asking for original files
    Then the original FIT file of each activity is stored next to its payload

  @AC-705 @N-06 @poc @deterministic
  Scenario: An activity with impossible measurements is set aside
    Given an activity whose elevation data cannot be true, such as 12,600 m of gain over 9 km
    When the activity is fetched
    Then it is stored apart from the other activities, with the reason
    And it is listed among the activities set aside
    And its values are not corrected or guessed

  @AC-706 @N-06 @J-01 @poc @deterministic
  Scenario: The latest activities are fetched from the daily view
    Given an activity whose elevation data cannot be true, such as 12,600 m of gain over 9 km
    When the athlete asks for the latest activities from the daily view
    Then the daily view says how many activities came, over which days, and how many were set aside
    And every activity fetched is stored locally

  @AC-710 @N-06 @J-01 @poc @deterministic
  Scenario: Activities are fetched from a day picked in the daily view, and listed with their effort
    Given an activity whose elevation data cannot be true, such as 12,600 m of gain over 9 km
    When the athlete asks for the activities since 1 January 2030 from the daily view
    Then the daily view says the activities came from Tuesday 1 January to Tuesday 29 January
    And the activities table lists the plausible run of Wednesday 2 January, its effort unknown without a heart rate profile

  @AC-707 @N-06 @poc @deterministic
  Scenario: A source failure is said in the daily view
    Given the activity source fails while listing the activities
    When the athlete asks for the latest activities from the daily view
    Then the daily view says the fetch failed, naming the activity source and the failed step
    And the athlete can ask for the latest activities again

  @AC-709 @N-06 @poc @deterministic
  Scenario Outline: A window that ends after today or spans more than a year is refused
    Given the athlete is connected to the activity source
    When on "<today>" the athlete asks for activities from "<since>" to "<until>"
    Then the fetch is refused as a window the product cannot read, and no fetch runs

    Examples:
      | today      | since      | until      |
      | 2030-01-04 | 2030-01-01 | 2030-01-05 |
      | 2030-01-04 | 2029-01-03 | 2030-01-04 |

  @AC-708 @N-06 @poc @deterministic
  Scenario: A refused key is said in the daily view
    Given the activity source rejects the personal key
    When the athlete asks for the latest activities from the daily view
    Then the daily view says the activity source refused the key and that a new one is needed
    And the athlete can ask for the latest activities again
