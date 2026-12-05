/**
 * Tests of the profile's messages that take values, in each language.
 */
import { describe, expect, it } from "vitest";

import {
  CONSTRAINTS_FORM_MESSAGES,
  FORM_MESSAGES,
  GOALS_FORM_MESSAGES,
  HEALTH_FORM_MESSAGES,
  PERFORMANCE_FORM_MESSAGES,
  SECTION_MESSAGES,
  SPORTS_FORM_MESSAGES,
  ZONE_MESSAGES,
} from "./messages";

/** A day, as the app writes it. */
const DAY = "Thursday 26 November";

/** Another day, as the app writes it. */
const OTHER_DAY = "Thursday 3 December";

/** A day, as the app writes it in French. */
const FRENCH_DAY = "jeudi 26 novembre";

/** Another day, as the app writes it in French. */
const FRENCH_OTHER_DAY = "jeudi 3 décembre";

/** A sport, as the app names it. */
const SPORT = "Water-polo";

describe("FORM_MESSAGES", () => {
  it("names the button editing a section", () => {
    expect(FORM_MESSAGES.en.editSection("Goals")).toBe("Edit Goals");
    expect(FORM_MESSAGES.fr.editSection("Objectifs")).toBe("Modifier Objectifs");
  });

  it("names the button removing an item", () => {
    expect(FORM_MESSAGES.en.removeItem("Race 1")).toBe("Remove Race 1");
    expect(FORM_MESSAGES.fr.removeItem("Course 1")).toBe("Supprimer Course 1");
  });
});

describe("SECTION_MESSAGES", () => {
  it("says when a value was tested", () => {
    expect(SECTION_MESSAGES.en.testedOn(DAY)).toBe(", tested Thursday 26 November");
    expect(SECTION_MESSAGES.fr.testedOn(FRENCH_DAY)).toBe(", mesurée le jeudi 26 novembre");
  });

  it("says a file cannot be read", () => {
    expect(SECTION_MESSAGES.en.unreadableFile("races.md")).toBe(
      "Could not read races.md: check the file.",
    );
    expect(SECTION_MESSAGES.fr.unreadableFile("races.md")).toBe(
      "Impossible de lire races.md : vérifiez le fichier.",
    );
  });

  it("says a value is missing", () => {
    expect(SECTION_MESSAGES.en.missingValue("Weight")).toBe("Weight: missing.");
    expect(SECTION_MESSAGES.fr.missingValue("Poids")).toBe("Poids : à renseigner.");
  });

  it("says a value is not readable", () => {
    expect(SECTION_MESSAGES.en.unreadableValue("Weight")).toBe(
      "Weight: not readable, check how it is written.",
    );
    expect(SECTION_MESSAGES.fr.unreadableValue("Poids")).toBe(
      "Poids : illisible, vérifiez sa saisie.",
    );
  });

  it("gives the role of a sport", () => {
    expect(SECTION_MESSAGES.en.sportRole("goal sport")).toBe(": goal sport");
    expect(SECTION_MESSAGES.fr.sportRole("sport objectif")).toBe(" : sport objectif");
  });

  it("gives the usual running volume", () => {
    expect(SECTION_MESSAGES.en.runningVolume("32.0 km")).toBe(
      "32.0 km a week, computed from the recorded runs",
    );
    expect(SECTION_MESSAGES.fr.runningVolume("32,0 km")).toBe(
      "32,0 km par semaine, calculés à partir des sorties enregistrées",
    );
  });

  it("names a coefficient set", () => {
    expect(SECTION_MESSAGES.en.coefficientSet("male")).toBe("male set");
    expect(SECTION_MESSAGES.fr.coefficientSet("homme")).toBe("coefficients homme");
  });

  it("describes a race", () => {
    expect(SECTION_MESSAGES.en.race("A", "Trail running", DAY)).toBe(
      ", A race: Trail running, Thursday 26 November",
    );
    expect(SECTION_MESSAGES.fr.race("A", "Trail", FRENCH_DAY)).toBe(
      ", course A : Trail, jeudi 26 novembre",
    );
  });

  it("gives a start time", () => {
    expect(SECTION_MESSAGES.en.at("08:30")).toBe(" at 08:30");
    expect(SECTION_MESSAGES.fr.at("08:30")).toBe(" à 08:30");
  });

  it("gives the climb of a race", () => {
    expect(SECTION_MESSAGES.en.climb("1200")).toBe(", 1200 m of climbing");
    expect(SECTION_MESSAGES.fr.climb("1200")).toBe(", 1200 m de dénivelé positif");
  });

  it("describes a weekly commitment", () => {
    expect(SECTION_MESSAGES.en.weeklyCommitment("Club", SPORT, "practice", "Tuesday")).toBe(
      "Club: Water-polo practice, every Tuesday",
    );
    expect(SECTION_MESSAGES.fr.weeklyCommitment("Club", SPORT, "entraînement", "mardi")).toBe(
      "Club : entraînement (Water-polo), chaque mardi",
    );
  });

  it("describes a dated commitment", () => {
    expect(SECTION_MESSAGES.en.datedCommitment("Cup", SPORT, "match", DAY)).toBe(
      "Cup: Water-polo match, Thursday 26 November",
    );
    expect(SECTION_MESSAGES.fr.datedCommitment("Coupe", SPORT, "match", "jeudi 26 novembre")).toBe(
      "Coupe : match (Water-polo), jeudi 26 novembre",
    );
  });

  it("lists the dates a weekly commitment is skipped", () => {
    expect(SECTION_MESSAGES.en.skippedOn([DAY, OTHER_DAY])).toBe(
      ", skipped on Thursday 26 November, Thursday 3 December",
    );
    expect(SECTION_MESSAGES.fr.skippedOn([FRENCH_DAY, FRENCH_OTHER_DAY])).toBe(
      ", sauf le jeudi 26 novembre, le jeudi 3 décembre",
    );
  });

  it("describes a body area at risk", () => {
    expect(SECTION_MESSAGES.en.healthArea("sprain", "to watch")).toBe(": sprain, now to watch");
    expect(SECTION_MESSAGES.fr.healthArea("entorse", "à surveiller")).toBe(
      " : entorse, actuellement à surveiller",
    );
  });

  it("gives the last episode of a body area", () => {
    expect(SECTION_MESSAGES.en.lastEpisode(DAY)).toBe(", last episode Thursday 26 November");
    expect(SECTION_MESSAGES.fr.lastEpisode(FRENCH_DAY)).toBe(
      ", dernier épisode le jeudi 26 novembre",
    );
  });
});

describe("ZONE_MESSAGES", () => {
  it("writes a range open above", () => {
    expect(ZONE_MESSAGES.en.above("276", "W")).toBe("above 276 W");
    expect(ZONE_MESSAGES.fr.above("276", "W")).toBe("au-dessus de 276 W");
  });

  it("writes a range open below", () => {
    expect(ZONE_MESSAGES.en.upTo("9.0", "km/h")).toBe("up to 9.0 km/h");
    expect(ZONE_MESSAGES.fr.upTo("9,0", "km/h")).toBe("jusqu'à 9,0 km/h");
  });

  it("writes a closed range", () => {
    expect(ZONE_MESSAGES.en.between("140", "158", "bpm")).toBe("140 to 158 bpm");
    expect(ZONE_MESSAGES.fr.between("140", "158", "bpm")).toBe("140 à 158 bpm");
  });

  it("writes a pace faster than a bound", () => {
    expect(ZONE_MESSAGES.en.fasterThan("4:02")).toBe("faster than 4:02 /km");
    expect(ZONE_MESSAGES.fr.fasterThan("4:02")).toBe("plus rapide que 4:02 /km");
  });

  it("writes a pace slower than a bound", () => {
    expect(ZONE_MESSAGES.en.slowerThan("6:42")).toBe("slower than 6:42 /km");
    expect(ZONE_MESSAGES.fr.slowerThan("6:42")).toBe("plus lente que 6:42 /km");
  });

  it("writes a pace range", () => {
    expect(ZONE_MESSAGES.en.paceBetween("4:02", "4:45")).toBe("4:02 to 4:45 /km");
    expect(ZONE_MESSAGES.fr.paceBetween("4:02", "4:45")).toBe("4:02 à 4:45 /km");
  });

  it("says what a system of ranges needs", () => {
    expect(ZONE_MESSAGES.en.systemNeeds("Power ranges")).toBe("Power ranges need: ");
    expect(ZONE_MESSAGES.fr.systemNeeds("Les plages de puissance")).toBe(
      "Les plages de puissance demandent : ",
    );
  });
});

describe("SPORTS_FORM_MESSAGES", () => {
  it("names the role of a sport", () => {
    expect(SPORTS_FORM_MESSAGES.en.roleOf(SPORT)).toBe("Role of Water-polo");
    expect(SPORTS_FORM_MESSAGES.fr.roleOf(SPORT)).toBe("Rôle : Water-polo");
  });

  it("names the level in a sport", () => {
    expect(SPORTS_FORM_MESSAGES.en.levelIn(SPORT)).toBe("Level in Water-polo");
    expect(SPORTS_FORM_MESSAGES.fr.levelIn(SPORT)).toBe("Niveau : Water-polo");
  });
});

describe("PERFORMANCE_FORM_MESSAGES", () => {
  it("names the day a reference was tested", () => {
    expect(PERFORMANCE_FORM_MESSAGES.en.testedOn("Threshold power")).toBe(
      "Threshold power tested on",
    );
    expect(PERFORMANCE_FORM_MESSAGES.fr.testedOn("Puissance au seuil")).toBe(
      "Puissance au seuil, date du test",
    );
  });
});

describe("GOALS_FORM_MESSAGES", () => {
  it("names a race by its place", () => {
    expect(GOALS_FORM_MESSAGES.en.race(2)).toBe("Race 2");
    expect(GOALS_FORM_MESSAGES.fr.race(2)).toBe("Course 2");
  });
});

describe("CONSTRAINTS_FORM_MESSAGES", () => {
  it("names a weekly commitment by its place", () => {
    expect(CONSTRAINTS_FORM_MESSAGES.en.weeklyCommitment(1)).toBe("Weekly commitment 1");
    expect(CONSTRAINTS_FORM_MESSAGES.fr.weeklyCommitment(1)).toBe("Engagement hebdomadaire 1");
  });

  it("names a skipped date by its place", () => {
    expect(CONSTRAINTS_FORM_MESSAGES.en.skippedDate(2)).toBe("Skipped date 2");
    expect(CONSTRAINTS_FORM_MESSAGES.fr.skippedDate(2)).toBe("Date annulée 2");
  });

  it("names the button removing a skipped date", () => {
    expect(CONSTRAINTS_FORM_MESSAGES.en.removeSkippedDate(2)).toBe("Remove skipped date 2");
    expect(CONSTRAINTS_FORM_MESSAGES.fr.removeSkippedDate(2)).toBe("Supprimer la date annulée 2");
  });

  it("names a dated commitment by its place", () => {
    expect(CONSTRAINTS_FORM_MESSAGES.en.datedCommitment(1)).toBe("Dated commitment 1");
    expect(CONSTRAINTS_FORM_MESSAGES.fr.datedCommitment(1)).toBe("Engagement ponctuel 1");
  });
});

describe("HEALTH_FORM_MESSAGES", () => {
  it("names a body area by its place", () => {
    expect(HEALTH_FORM_MESSAGES.en.bodyArea(2)).toBe("Body area 2");
    expect(HEALTH_FORM_MESSAGES.fr.bodyArea(2)).toBe("Zone corporelle 2");
  });
});
