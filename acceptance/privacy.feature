Feature: Privacy of what leaves the athlete's computer
  As an athlete sharing health data with my coach
  I want my identity to stay out of what is sent to external services
  So that my health data cannot be tied back to me outside my own computer

  @AC-800 @N-14 @draft @deterministic
  Scenario: The athlete's identifiers are removed before a model call
    Given the athlete's identifiers include their first name and home town
    When the athlete writes a message containing their first name and home town
    Then the message sent to the language model contains neither of them
    And the coach still answers the message

  @AC-801 @N-14 @draft @deterministic
  Scenario: A payload that still carries an identifier is never sent
    Given the athlete's identifiers include their first name
    When code builds a model request that contains the first name
    Then no request reaches the language model
    And the error does not repeat the identifier

  @AC-802 @N-13 @draft @deterministic
  Scenario: No model call once the monthly token budget is spent
    Given the tokens logged this month reach the monthly budget
    When the coach needs a language model
    Then no request reaches the language model
    And the athlete is told the monthly budget is spent
