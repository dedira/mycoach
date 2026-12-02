Feature: Daily coaching loop
  As a busy athlete
  I want a brief before and a debrief after each session
  So that I get follow-up in less than a minute a day

  @AC-300 @N-09 @J-04 @poc @deterministic
  Scenario: The brief shows today's session of the latest version of the week, and why it is there
    Given the week's plan is stored and today is its Wednesday
    When the athlete opens the app on that Wednesday
    Then the brief shows Wednesday's session of the latest version, with why it is there and how to run it

  @AC-321 @N-01 @N-20 @poc @deterministic
  Scenario: The daily view shows where the week sits in the season
    Given an A race is 8 weeks away
    When the athlete opens the daily view
    Then the header says 8 weeks before the race, in its specific build until the taper starts

  @AC-322 @N-20 @poc @deterministic
  Scenario: The header says it is race day
    Given an A race is today
    When the athlete opens the daily view
    Then the header says it is race day, naming the race, without a week count

  @AC-323 @N-20 @poc @deterministic
  Scenario: The header counts the days in the last week before the race
    Given an A race is 3 days away
    When the athlete opens the daily view
    Then the header says 3 days before the race

  @AC-315 @N-06 @N-09 @J-04 @poc @deterministic
  Scenario: A session said done from the brief is recorded with its effort, without a call to a model
    Given the week's plan is stored and today is its Wednesday
    When the athlete opens the app on that Wednesday
    And the athlete says from the brief they did Wednesday's session, with an effort of 2
    Then the session is recorded as done today with an effort of 2
    And the brief says it is done, and the coach does not plan the week again

  @AC-316 @N-03 @N-09 @N-12 @J-04 @poc @deterministic
  Scenario: Skipping today's session from the brief replans the days to come
    Given the week's plan is stored and today is its Wednesday
    When the athlete opens the app on that Wednesday
    And the athlete skips Wednesday's session from the brief
    Then the session is recorded as skipped today
    And the week strip shows the rest of the week planned again by the coach
    And the new version does not plan that session again on Wednesday

  @AC-317 @N-09 @J-04 @poc @deterministic
  Scenario: Doing something else today is told to the coach in the chat
    Given the week's plan is stored and today is its Wednesday
    When the athlete opens the app on that Wednesday
    And the athlete says from the brief they do something else today
    Then the chat shows its box starting with "Today, instead: ", for the athlete to complete

  @AC-301 @N-06 @N-09 @J-04 @poc @deterministic
  Scenario: A new activity triggers a debrief
    Given a session was planned today
    When the matching activity is imported
    Then the coach compares planned and actual duration and intensity
    And the coach asks for the perceived effort in a single question

  @AC-306 @N-06 @N-07 @J-04 @poc @deterministic
  Scenario: Opening the app debriefs the recent activities without effort
    Given running, cycling and swimming activities were imported this week
    And the athlete wrote no heart rate profile
    And the athlete reported afterwards a moderate effort for Friday's indoor ride
    When the athlete opens the app
    Then the coach lists the other activities of the last 7 days, newest day first
    And the chat of the daily view asks for their perceived effort in a single question

  @AC-307 @N-06 @N-07 @J-04 @poc @deterministic
  Scenario: An effort given in answer to the debrief closes it
    Given a 45-minute indoor ride was imported for Friday
    And the athlete wrote no heart rate profile
    When the athlete opens the app
    Then the chat of the daily view gives the example answer "RPE 5 pour le vélo d'hier"
    When the athlete writes "RPE 5 pour le vélo d'hier"
    Then the coach has nothing to debrief
    And the chat of the daily view no longer asks it once the app is opened again

  @AC-302 @N-07 @J-04 @poc @deterministic
  Scenario: A free-text check-in is understood
    When the athlete writes "legs heavy, slept badly, RPE 7"
    Then a check-in is stored with an effort of 7, heavy legs and poor sleep
    And the coach does not ask again for information already given

  @AC-303 @N-06 @J-09 @poc @deterministic
  Scenario: A missing activity is flagged, not assumed
    Given a session was planned yesterday
    And no activity was imported for yesterday
    When the athlete opens the app
    Then the coach asks whether the session happened
    And the session is not counted as done

  @AC-304 @N-06 @J-09 @poc @deterministic
  Scenario: A manual description replaces a missing activity
    Given the coach asked whether yesterday's run happened
    When the athlete answers "yes, 50 minutes easy, no watch"
    Then an activity is recorded as manually described, 50 minutes, easy intensity
    And it contributes to the load

  @AC-305 @N-06 @poc @deterministic
  Scenario: Fallback import from a file
    Given the activity source is unavailable
    When the athlete uploads a FIT or GPX file
    Then the activity is imported with the same content as through the activity source

  @AC-308 @N-06 @N-07 @J-04 @poc @deterministic
  Scenario: An effort is rated in one tap from the activities table
    Given a 45-minute indoor ride was imported for Friday
    And the athlete wrote no heart rate profile
    When the athlete opens the app
    Then the ride's effort in the activities table opens the efforts from 1 to 10
    When the athlete taps 5 for Friday's indoor ride
    Then the ride is recorded with an effort of 5, without a call to a model
    And the coach has nothing to debrief

  @AC-309 @N-06 @N-07 @poc @deterministic
  Scenario: An effort tapped twice is recorded once
    Given a 45-minute indoor ride was imported for Friday
    And the athlete wrote no heart rate profile
    When the same tap of 5 for Friday's indoor ride is sent twice
    Then the ride is recorded with an effort of 5, without a call to a model
    And the coach has nothing to debrief

  @AC-310 @N-06 @N-07 @poc @deterministic
  Scenario: A new tap on an activity already rated replaces its effort
    Given a 45-minute indoor ride was imported for Friday
    And the athlete wrote no heart rate profile
    When the athlete taps 5 for Friday's indoor ride, then taps 7 on it again
    Then the ride's effort is 7, rated by the athlete, without a call to a model

  @AC-311 @N-06 @N-07 @poc @deterministic
  Scenario: A tap sent again after its effort was removed is refused
    Given a 45-minute indoor ride was imported for Friday
    And the athlete wrote no heart rate profile
    When the athlete taps 5 for Friday's indoor ride, removes that effort, then the same tap arrives again
    Then the late tap is refused as removed, and no effort is recorded for the ride

  @AC-312 @N-02 @N-06 @N-07 @J-04 @poc @deterministic
  Scenario: An activity whose effort was estimated from heart rate is shown with its source and can be corrected
    Given a 45-minute indoor ride was imported for Friday
    When the athlete opens the app
    Then the activities table shows Friday's indoor ride with a moderate effort estimated from its heart rate
    When the athlete taps 7 for Friday's indoor ride
    Then the ride is recorded with an effort of 7, without a call to a model
    And the coach has nothing to debrief

  @AC-313 @N-06 @N-12 @J-04 @poc @deterministic
  Scenario: An activity removed from the activities table leaves with its effort, and Undo brings both back
    Given a 45-minute indoor ride was imported for Friday
    And the athlete wrote no heart rate profile
    When the athlete opens the app
    And the athlete taps 5 for Friday's indoor ride
    And the athlete removes Friday's indoor ride from the activities table
    Then the ride is no longer listed, and no effort is recorded for it
    When the athlete undoes the removal
    Then the ride is recorded with an effort of 5, without a call to a model
    And the activities table lists the ride again

  @AC-314 @N-06 @poc @deterministic
  Scenario: A removed activity comes back, without its effort, when its day is fetched again
    Given a 45-minute indoor ride was imported for Friday
    And the athlete wrote no heart rate profile
    And the athlete rated Friday's indoor ride 5, then removed it
    When the athlete fetches Friday's activities again
    Then the ride is listed again, its effort unknown

  @AC-318 @N-02 @N-06 @J-04 @poc @deterministic
  Scenario: The effort that counts is outlined next to the heart rate one
    Given the athlete's threshold power is 230 watts
    And a 45-minute indoor ride was imported for Friday
    When the athlete opens the app
    Then the activities table shows Friday's indoor ride with two effort badges in their band colours
    And only the maximal effort estimated from its power is outlined

  @AC-320 @N-02 @N-06 @poc @deterministic
  Scenario: An effort estimated from power says its measure in the activities table
    Given the athlete's threshold power is 230 watts
    And a virtual ride with power and without heart rate was imported for Saturday
    When the athlete opens the app
    Then the activities table shows the virtual ride with an effort estimated from its power, which counts
