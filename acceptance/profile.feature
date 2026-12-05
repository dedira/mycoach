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

  @AC-1120 @N-12 @N-20 @poc @deterministic
  Scenario: The zones are computed from the athlete's references
    Given the athlete's resting heart rate is 50 bpm, maximal heart rate 190 bpm, VMA 16 km/h and threshold power 230 watts
    When the athlete opens the profile page
    Then the Training zones section lists each zone with its name, its heart rate range in bpm, its speed range in km/h and pace per km, and its power range in watts

  @AC-1121 @N-12 @poc @deterministic
  Scenario: The zones follow a reference changed in the Performance section
    Given the athlete's performance references are recorded with a threshold power of 230 watts
    When the athlete sets the threshold power to 250 watts and saves the Performance section
    Then the power ranges of the Training zones section are computed from 250 watts

  @AC-1122 @N-06 @poc @deterministic
  Scenario: A zone set without its reference says what is missing
    Given the athlete gave no VMA
    When the athlete opens the profile page
    Then the Training zones section says the speed ranges need a VMA, and shows the other ranges

  @AC-1105 @N-12 @poc @deterministic
  Scenario: The athlete updates the weight
    Given the athlete's weight is recorded
    When the athlete sets the weight to 71 kg and saves the Morphology section
    Then the profile page shows 71 kg with today's date

  @AC-1106 @N-12 @poc @deterministic
  Scenario: A weight that cannot be true is refused
    Given the athlete's weight is recorded
    When the athlete sets the weight to 0 kg and saves the Morphology section
    Then the Morphology section is refused for its weight, and nothing is saved

  @AC-1123 @N-12 @poc @deterministic
  Scenario: A section whose file the coach cannot read is not saved
    Given the training references file is not valid
    When the athlete sets the weight to 71 kg and saves the Morphology section
    Then the save is refused naming the training references file, which is left as it was

  @AC-1107 @N-02 @N-06 @poc @deterministic
  Scenario: A new threshold power changes the efforts estimated from power at once
    Given the athlete's threshold power is 230 watts
    And a virtual ride with power and without heart rate was imported for Saturday
    When the athlete saves the Performance section with a threshold power of 250 watts
    Then the ride counts with a moderate effort estimated from its power

  @AC-1108 @N-06 @poc @deterministic
  Scenario: A resting heart rate above the maximal one is refused
    Given the athlete's performance references are recorded with a maximal heart rate of 190 bpm
    When the athlete sets the resting heart rate to 195 bpm and saves the Performance section
    Then the Performance section is refused for its resting heart rate, and nothing is saved

  @AC-1109 @N-06 @N-12 @poc @deterministic
  Scenario: Each reference says when it was tested
    Given the athlete's performance references are recorded, each with the day it was tested
    When the athlete opens the profile page
    Then the Performance section shows each reference with the day it was tested

  @AC-1127 @N-06 @N-12 @poc @deterministic
  Scenario: A save keeps the day each reference was tested
    Given the athlete's performance references are recorded, each with the day it was tested
    When the athlete sets the threshold power to 250 watts and saves the Performance section
    Then each reference of the Performance section keeps the day it was tested

  @AC-1128 @N-06 @poc @deterministic
  Scenario: A test day after today is refused
    Given the athlete's performance references are recorded, each with the day it was tested
    When the Performance section is saved with the threshold power tested tomorrow
    Then the save is refused naming the threshold power, and no file of the section changes

  @AC-1110 @N-01 @poc @deterministic
  Scenario: A race date changed in the Goals section moves the season plan
    Given the week's plan is stored and today is its Wednesday
    When the athlete moves the A race from 7 April 2030 to 14 April 2030 and saves the Goals section
    Then the header counts the weeks left before 14 April 2030
    And the season's taper ends on 14 April 2030
    And the coach plans the rest of the week again by itself

  @AC-1111 @N-01 @poc @deterministic
  Scenario: A race added as B joins the goals
    Given the athlete's races are recorded for 20 January 2030 and 7 April 2030
    When the athlete adds a B race of 25 km and 800 m of climbing on 10 March 2030 and saves the Goals section
    Then the Goals section lists it with priority B, between the recorded races by date

  @AC-1112 @N-01 @poc @deterministic
  Scenario Outline: A race in the past or without a distance is refused
    Given the athlete's races are recorded for 20 January 2030 and 7 April 2030
    When the athlete adds a race <flaw> and saves the Goals section
    Then the Goals section is refused naming its <field>, and nothing is saved

    Examples:
      | flaw              | field    |
      | dated in the past | date     |
      | with no distance  | distance |

  @AC-1129 @N-01 @poc @deterministic
  Scenario: A race listed twice is refused
    Given the athlete's races are recorded for 20 January 2030 and 7 April 2030
    When the Goals section is saved with the A race listed twice
    Then the save is refused naming the second listing, and the races file is left as it was

  @AC-1113 @N-03 @N-04 @poc @deterministic
  Scenario: A water-polo practice moved to another weekday moves the plan
    Given the week's plan is stored and today is its Wednesday
    When the athlete moves the water-polo practice from Tuesday to Thursday and saves the Constraints and availability section
    Then the profile holds the practice on Thursday
    And the coach plans the rest of the week again by itself
    And the new version passes every rule with the practice on Thursday

  @AC-1114 @N-03 @poc @deterministic
  Scenario: Less time on a weekday is respected by the next plan
    Given the week's plan is stored and today is its Wednesday
    And a session longer than 20 minutes is planned on Saturday
    When the athlete sets Saturday to 20 minutes and saves the Constraints and availability section
    Then the coach plans the rest of the week again by itself
    And no session of the new version lasts more than 20 minutes on Saturday

  @AC-1115 @N-03 @poc @deterministic
  Scenario: A commitment that lasts no time is refused
    Given the athlete's profile, performance references, races and constraints are stored
    When the athlete adds a weekly commitment of 0 minutes and saves the Constraints and availability section
    Then the Constraints and availability section is refused for its duration, and nothing is saved

  @AC-1103 @N-01 @N-12 @poc @deterministic
  Scenario: The athlete sets the role of each sport in the Profile section
    Given the week's plan is stored and today is its Wednesday
    When the athlete makes trail running the goal at an intermediate level, cycling and strength cross-training and water-polo a fixed commitment, and saves the Profile section
    Then the profile holds each sport with its role, and the level of the goal sport
    And the coach plans the rest of the week again by itself

  @AC-1133 @N-01 @N-12 @poc @evaluated
  Scenario: The goal sport carries the week's key sessions
    Given the athlete made trail running the goal at an intermediate level, cycling cross-training and swimming not practised in the Profile section
    When the coach plans the week
    Then the week's key sessions are in trail running or running, pitched at an intermediate level
    And cycling holds only aerobic work at lower impact, and no session is in swimming

  @AC-1104 @N-01 @deprecated @deterministic
  Scenario: A running volume that cannot be true is refused
    The usual running volume is no longer typed: the coach computes it from the runs
    recorded (ADR 0027), so there is nothing to refuse.

  @AC-1124 @N-01 @poc @deterministic
  Scenario: A goal sport without a level is refused
    Given the athlete's profile, performance references, races and constraints are stored
    When the athlete makes running a goal sport without a level and saves the Profile section
    Then the Profile section is refused for its level, and nothing is saved

  @AC-1130 @N-01 @N-12 @poc @deterministic
  Scenario: The Profile section shows the usual running volume of the weeks before this one
    Given the week's plan is stored and today is its Wednesday
    When the athlete reads the profile
    Then the Profile section gives a usual running volume of 11.9 km a week

  @AC-1131 @N-01 @poc @deterministic
  Scenario: A goal sport without a level is refused by the API too
    Given the athlete's profile, performance references, races and constraints are stored
    When the Profile section is sent with running a goal sport without a level
    Then the save is refused naming the level, and no sports file is written

  @AC-1132 @N-01 @poc @deterministic
  Scenario: A session in a sport the athlete does not practise breaks the plan
    Given the athlete said they do not practise road cycling
    And the week's plan holds a road cycling session
    When the athlete shows the week's plan
    Then the plan is shown as not passing the rules, naming "constraints/sports"

  @AC-1116 @N-11 @N-21 @poc @deterministic
  Scenario: A body area at risk saved in the Health section shapes the plan's prevention
    Given the week's plan is stored and today is its Wednesday
    When the athlete adds the ankle with recurrent sprains, currently fine, and saves the Health section
    Then the profile holds that area with its history and status
    And the coach plans the rest of the week again by itself
    And the new version passes every rule and keeps a strength or mobility session

  @AC-1134 @N-11 @N-21 @poc @evaluated
  Scenario: A body area to watch or painful eases the load on it
    Given the athlete recorded the ankle as painful and the knee as to watch in the Health section
    When the coach plans the week
    Then no hard session, interval or test loads the ankle, and the load moves to sports that spare it
    And the knee gets no sharp rise and no new hard session, and each area gets its prevention work

  @AC-1117 @N-11 @poc @deterministic
  Scenario: A hard session that loads a body area said painful breaks the rules
    Pain told in the chat, with its questions and red flags (AC-400 to AC-402), is not
    built yet; a painful area of the Health section puts that area in conservative mode
    until the athlete sets it back to watch or fine.
    Given the athlete said their ankle is painful in the Health section
    And the week's plan holds a hard run
    When the athlete shows the week's plan
    Then the plan is shown as not passing the rules, naming "rules/conservative-mode"

  @AC-1135 @N-11 @poc @deterministic
  Scenario: Today asks about a painful body area on its check-in day
    Given the week's plan is stored and today is its Wednesday
    And the athlete said their ankle is painful since Monday in the Health section
    When the athlete opens the app on that Wednesday
    Then today asks how the ankle feels, its last episode on Monday, and points to the Health section

  @AC-1125 @N-11 @poc @deterministic
  Scenario: A body area without its history is refused
    Given the athlete's profile, performance references, races and constraints are stored
    When the athlete adds the knee without its history and saves the Health section
    Then the Health section is refused for its history, and nothing is saved

  @AC-1118 @N-08 @NFR-U2 @poc @evaluated
  Scenario: Short answers are preferred
    Given the athlete set the answer length to short in the Interaction preferences section
    When the coach plans the rest of the week again
    Then the week's texts are short, with the reason first

  @AC-1119 @N-08 @poc @deterministic
  Scenario: The preferences saved are those the coach is given
    Given the week's plan is stored and today is its Wednesday
    When the athlete sets the answer length to detailed and saves the Interaction preferences section
    Then the profile holds the answer length detailed and the reasons always given
    And no replanning is asked for
    When the athlete asks the coach to replan this week
    Then the coach is asked for detailed answers, and its new version is the plan

  @AC-1126 @N-08 @poc @deterministic
  Scenario: The athlete chooses short answers in the Interaction preferences section
    Given the athlete's profile, performance references, races and constraints are stored
    When the athlete chooses short answers with the reasons on demand and saves the Interaction preferences section
    Then the Interaction preferences section shows short answers, reasons on demand
