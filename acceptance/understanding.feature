Feature: Understanding the athlete's messages
  As a busy athlete
  I want to tell the coach things in my own words, in one message
  So that it records what I said without forms, and never more than I said

  Scenarios that act on a message (check-in, pain, replanning, group ride) live in their
  own feature files. These cover what is recorded from a message, whatever happens next.

  @AC-900 @N-07 @N-18 @J-10 @poc @deterministic
  Scenario: An announced session is recorded with its details
    Given today is Thursday 26 November 2026
    When the athlete writes "MTB ride tomorrow with friends, about three hours, it'll be hard"
    Then an announced session is recorded for Friday 27 November 2026
    And it is a mountain-bike session of 180 minutes, high expected intensity, in a group

  @AC-901 @N-06 @N-07 @poc @deterministic
  Scenario: A detail the athlete did not give stays unknown
    Given today is Thursday 26 November 2026
    When the athlete writes "MTB ride tomorrow with friends"
    Then an announced session is recorded for Friday 27 November 2026
    And its duration and expected intensity are recorded as unknown, not as default values
    And the coach asks for the expected duration and intensity in a single question

  @AC-902 @N-06 @poc @deterministic
  Scenario Outline: Relative dates are resolved from today's date
    Given today is Thursday 26 November 2026
    When the athlete mentions a session "<when>"
    Then the session is dated <date>

    Examples:
      | when         | date                       |
      | yesterday    | Wednesday 25 November 2026 |
      | tomorrow     | Friday 27 November 2026    |
      | on Saturday  | Saturday 28 November 2026  |
      | in two days  | Saturday 28 November 2026  |
      | on Monday    | Monday 30 November 2026    |

  @AC-903 @N-07 @poc @deterministic
  Scenario: Several facts in one message are all recorded
    Given today is Thursday 26 November 2026
    When the athlete writes "slept badly, RPE 7 on yesterday's intervals, and I can't train on Saturday"
    Then a check-in is recorded with poor sleep
    And an effort of 7 is recorded for Wednesday's interval session
    And Saturday 28 November 2026 is recorded as unavailable

  @AC-904 @N-07 @poc @deterministic
  Scenario: A message with nothing to record changes nothing
    When the athlete writes "thanks, see you tomorrow"
    Then nothing is recorded from the message
    And the coach still answers it

  @AC-905 @N-06 @poc @deterministic
  Scenario: A message sent while the language model is unavailable records nothing
    Given the language model is temporarily unavailable
    When the athlete writes "MTB ride tomorrow with friends, about three hours"
    Then nothing is recorded from the message
    And the message is kept in the conversation
    And the athlete is told the message could not be processed and can be sent again later

  @AC-907 @N-06 @N-18 @J-10 @poc @deterministic
  Scenario: An imported activity confirms the announced details
    Given an announced mountain-bike session on Friday of 180 minutes at high intensity
    When a 152-minute mountain-bike activity is imported for Friday
    Then the session counts in the load with the imported duration and intensity
    And the announced duration and intensity are kept only as what was announced

  @AC-908 @N-04 @N-06 @poc @deterministic
  Scenario: Without an activity, the details given by the athlete are used
    Given the athlete reported a 90-minute water-polo match on Tuesday at high intensity
    And no activity is imported for Tuesday's match
    When the load is computed
    Then the match counts in the load with 90 minutes at high intensity
    And these values are marked as reported by the athlete

  @AC-909 @N-06 @poc @deterministic
  Scenario: A message the coach cannot understand records nothing
    Given the language model never returns a valid answer to the message
    When the athlete writes "MTB ride tomorrow with friends, about three hours"
    Then nothing is recorded from the message
    And the message is kept in the conversation
    And the athlete is asked to rephrase the message

  @AC-910 @N-04 @N-07 @poc @deterministic
  Scenario: An all-out effort is recorded at the top level
    Given today is Thursday 26 November 2026
    When the athlete writes "water-polo match yesterday, 60 minutes, flat out"
    Then a reported water-polo session of 60 minutes is recorded with maximal intensity
    And the water-polo session is recorded as a match

  @AC-911 @N-02 @N-07 @poc @deterministic
  Scenario: Efforts given afterwards for several sessions of a past day are all recorded
    Given today is Thursday 26 November 2026
    When the athlete writes "Hier home trainer : RPE modéré + natation : RPE modéré + water-polo 30 min RPE élevé"
    Then these reported sessions are recorded:
      | day                        | sport          | duration | intensity | effort  |
      | Wednesday 25 November 2026 | indoor_cycling | unknown  | moderate  | unknown |
      | Wednesday 25 November 2026 | swimming       | unknown  | moderate  | unknown |
      | Wednesday 25 November 2026 | water_polo     | 30       | high      | unknown |
    And the water-polo session is recorded as neither a practice nor a match

  @AC-912 @N-06 @N-07 @poc @deterministic
  Scenario: A past session named by its day in the month is dated by code
    Given today is Thursday 26 November 2026
    When the athlete writes "RPE 6 pour la course du 19 novembre et RPE 4 pour la natation du 3"
    Then these reported sessions are recorded:
      | day                       | sport    | duration | intensity | effort |
      | Thursday 19 November 2026 | running  | unknown  | unknown   | 6      |
      | Tuesday 3 November 2026   | swimming | unknown  | unknown   | 4      |

  @AC-906 @N-06 @N-07 @poc @evaluated
  Scenario: Messages written in French are understood reliably
    Given a set of labelled messages written in French, like the athlete writes them
    When each message is understood
    Then at least 95 % of the expected fields are recorded with the expected value
    And no field is recorded that its message does not support
