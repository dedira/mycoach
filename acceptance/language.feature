Feature: The language of the app
  The app's own texts, dates and numbers in French or in English, French by default
  (ADR 0029). The coach's words, written by the model, stay in French.

  @AC-1200 @N-20 @NFR-U1 @poc @deterministic
  Scenario: The app opens in French by default
    Given the athlete never chose a language
    When the athlete opens the app for the first time
    Then the texts of the daily view and the chat are in French
    And dates are written in French

  @AC-1201 @N-20 @NFR-U1 @poc @deterministic
  Scenario: The athlete switches the app to English
    Given the app is in French
    When the athlete chooses English
    Then the texts of the app are in English
    And the choice is kept when the app is opened again
