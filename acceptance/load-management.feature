Feature: Global load management across sports
  As a multi-sport athlete
  I want every activity to count in my load
  So that I avoid overload and injury

  @AC-200 @N-02 @J-03 @poc @deterministic
  Scenario: Every activity contributes to the load
    Given running, cycling and swimming activities were imported this week
    And the athlete reported a 60-minute water-polo match this week at moderate intensity
    When the load is computed
    Then each activity and the match contribute to the weekly load
    And the load is split into systemic and mechanical components
    And only the activities on foot add mechanical load

  @AC-206 @N-02 @N-07 @J-03 @poc @deterministic
  Scenario: A level given after the session rates its imported activity
    Given a 45-minute indoor ride was imported for Friday
    And the athlete reported afterwards a moderate effort for Friday's indoor ride
    When the load is computed
    Then the ride counts with its imported duration and an effort estimated from the moderate level, with its range

  @AC-207 @N-02 @poc @deterministic
  Scenario: The load names the heart rate profile it lacks
    Given the athlete wrote no heart rate profile
    When the load is computed
    Then the load says the heart rate cross-check is off and names the file it looks for

  @AC-208 @N-02 @N-06 @poc @deterministic
  Scenario: An activity with heart rate counts with an effort estimated from it
    Given a 45-minute indoor ride was imported for Friday
    When the load is computed
    Then the ride counts with a moderate effort estimated from its heart rate, with its range

  @AC-209 @N-02 @N-06 @poc @deterministic
  Scenario Outline: A hard average heart rate is placed by the athlete's lactate threshold
    Given the athlete's lactate threshold heart rate is <threshold>
    And a run with heart rate was imported for Wednesday
    When the load is computed
    Then the run counts with <effort>

    Examples:
      | threshold | effort                                          |
      | 130       | a high effort estimated from its heart rate     |
      | 160       | a moderate effort estimated from its heart rate |
      | unknown   | an unknown effort                               |

  @AC-210 @N-02 @N-06 @poc @deterministic
  Scenario: An activity without heart rate keeps an unknown effort
    Given a run without heart rate was imported for Thursday
    When the load is computed
    Then the run counts with an unknown effort

  @AC-201 @N-02 @N-04 @J-03 @poc @deterministic
  Scenario: A hard water-polo match softens the next day's intervals
    Given a water-polo match took place on Tuesday evening
    And intervals are planned on Wednesday morning
    When the athlete reports an effort of 9 out of 10 for the match
    Then the coach proposes to soften or postpone the Wednesday session
    And the proposal states the reason

  @AC-202 @N-02 @N-04 @J-03 @poc @deterministic
  Scenario: An easy water-polo match keeps the plan
    Given a water-polo match took place on Tuesday evening
    And intervals are planned on Wednesday morning
    When the athlete reports an effort of 4 out of 10 for the match
    Then the Wednesday intervals are kept

  @AC-203 @N-18 @J-10 @poc @deterministic
  Scenario: An announced group ride becomes the week's intensity
    Given a tempo run is planned on Sunday
    When the athlete announces a hard group mountain-bike ride on Saturday
    Then Saturday is counted as a high or maximal intensity session
    And the coach proposes to replace the Sunday tempo run by an easy session or rest

  @AC-204 @N-18 @J-10 @poc @deterministic
  Scenario: An unannounced group session is absorbed after the fact
    Given no session was planned on Saturday
    When a 3-hour road cycling activity with high heart rate is imported for Saturday
    Then the activity is counted in the load
    And the coach proposes to rebalance the following days

  @AC-205 @N-18 @J-10 @poc @evaluated
  Scenario: The coach does not moralise about group sessions
    When the athlete announces or completes an unplanned group session
    Then the coach's message is supportive and focused on adapting the plan
