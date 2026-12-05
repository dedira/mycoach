/**
 * Tests of the daily view's texts with values: each one, in both languages, takes every
 * value it is given, which the type check alone does not catch.
 */
import { describe, expect, it } from "vitest";

import { ACTIVITIES_MESSAGES } from "./activities";
import { EFFORT_MESSAGES } from "./effort";
import { LOAD_MESSAGES } from "./load";
import { MEMORY_MESSAGES } from "./coach";
import { SEASON_MESSAGES } from "./season";
import { PAIN_CHECK_IN_MESSAGES, TODAY_MESSAGES } from "./today";
import { WATER_POLO_MESSAGES } from "./waterPolo";
import { PLANNING_MESSAGES, WEEK_MESSAGES } from "./week";

const { en: activitiesEn, fr: activitiesFr } = ACTIVITIES_MESSAGES;
const { en: effortEn, fr: effortFr } = EFFORT_MESSAGES;
const { en: loadEn, fr: loadFr } = LOAD_MESSAGES;
const { en: memoryEn, fr: memoryFr } = MEMORY_MESSAGES;
const { en: seasonEn, fr: seasonFr } = SEASON_MESSAGES;
const { en: painEn, fr: painFr } = PAIN_CHECK_IN_MESSAGES;
const { en: todayEn, fr: todayFr } = TODAY_MESSAGES;
const { en: waterPoloEn, fr: waterPoloFr } = WATER_POLO_MESSAGES;
const { en: planningEn, fr: planningFr } = PLANNING_MESSAGES;
const { en: weekEn, fr: weekFr } = WEEK_MESSAGES;

describe("the activities table's texts", () => {
  it("say what was saved", () => {
    expect(activitiesEn.savedFor("Run, Monday 1 June", 6)).toBe(
      "Saved for Run, Monday 1 June: 6/10.",
    );
    expect(activitiesFr.savedFor("Course, lundi 1 juin", 6)).toBe(
      "Enregistré pour Course, lundi 1 juin : 6/10.",
    );
  });

  it("count the activities since their first day", () => {
    expect(activitiesEn.count(2, "Monday 1 June")).toBe("2 activities, since Monday 1 June");
    expect(activitiesFr.count(1, null)).toBe("1 activité");
  });

  it("number the page", () => {
    expect(activitiesEn.page(2, 5)).toBe("Page 2 of 5");
    expect(activitiesFr.page(2, 5)).toBe("Page 2 sur 5");
  });

  it("name an activity without a name by its sport", () => {
    expect(activitiesEn.unnamed("swim")).toBe("swim (no name)");
    expect(activitiesFr.unnamed("swim")).toBe("swim (sans nom)");
  });

  it("offer to rate or change an effort", () => {
    expect(activitiesEn.rateLabel("Run", "effort unknown", false)).toBe(
      "Run: effort unknown. Rate it",
    );
    expect(activitiesFr.rateLabel("Course", "Facile 3 sur 10", true)).toBe(
      "Course : Facile 3 sur 10. Le modifier",
    );
  });

  it("say an effort that cannot be rated", () => {
    expect(activitiesEn.unrateableSaid("effort unknown")).toBe("effort unknown:");
    expect(activitiesFr.unrateableSaid("effort inconnu")).toBe("effort inconnu :");
  });

  it("say the heart rate's effort apart", () => {
    expect(activitiesEn.heartRateTitle("Easy", 3)).toBe("Heart rate: Easy 3 of 10, does not count");
    expect(activitiesFr.heartRateTitle("Facile", 3)).toBe(
      "Fréquence cardiaque : Facile 3 sur 10, non retenu",
    );
  });

  it("name the removal of an activity", () => {
    expect(activitiesEn.removeLabel("Run")).toBe("Remove Run");
    expect(activitiesFr.removeLabel("Course")).toBe("Supprimer Course");
  });

  it("say what was removed", () => {
    expect(activitiesEn.removed("Run", true)).toBe("Removed Run, with the effort given to it.");
    expect(activitiesFr.removed("Course", false)).toBe("Supprimé : Course.");
  });

  it("say what a fetch brought", () => {
    expect(activitiesEn.fetched(1, "1 June", "7 June", 2)).toBe(
      "Fetched 1 activity from 1 June to 7 June, 2 set aside for impossible measurements.",
    );
    expect(activitiesFr.fetched(3, "1 juin", "7 juin", 0)).toBe(
      "3 activités récupérées du 1 juin au 7 juin.",
    );
  });
});

describe("the effort's texts", () => {
  it("name an effort of the scale", () => {
    expect(effortEn.scaleEffort(4, "Moderate")).toBe("Effort 4 of 10, Moderate");
    expect(effortFr.scaleEffort(4, "Modéré")).toBe("Effort 4 sur 10, Modéré");
  });

  it("say the effort that counts and its source", () => {
    expect(effortEn.counted("Easy", 2, "rated by you")).toBe("Easy 2 of 10, rated by you, counts");
    expect(effortFr.counted("Facile", 2, "noté par vous")).toBe(
      "Facile 2 sur 10, noté par vous, retenu",
    );
  });

  it("name a zone", () => {
    expect(effortEn.zone(2)).toBe("zone 2");
    expect(effortFr.zone(2)).toBe("zone 2");
  });
});

describe("the water-polo texts", () => {
  it("name the steps of the duration", () => {
    expect(waterPoloEn.minus(5)).toBe("Minus 5 minutes");
    expect(waterPoloFr.minus(5)).toBe("Moins 5 minutes");
    expect(waterPoloEn.plus(5)).toBe("Plus 5 minutes");
    expect(waterPoloFr.plus(5)).toBe("Plus 5 minutes");
  });

  it("say what was saved", () => {
    expect(waterPoloEn.saved("Water-polo match", "90 min", 7)).toBe(
      "Saved Water-polo match: 90 min, effort 7/10.",
    );
    expect(waterPoloFr.saved("Match de water-polo", "90 min", 7)).toBe(
      "Enregistré : Match de water-polo, 90 min, effort 7/10.",
    );
  });

  it("offer to correct a session", () => {
    expect(waterPoloEn.correctLabel("Water-polo", "effort unknown")).toBe(
      "Water-polo: effort unknown. Correct it",
    );
    expect(waterPoloFr.correctLabel("Water-polo", "effort inconnu")).toBe(
      "Water-polo : effort inconnu. La corriger",
    );
  });

  it("say a session was already removed", () => {
    expect(waterPoloEn.alreadyRemoved("Water-polo")).toBe("Water-polo was already removed.");
    expect(waterPoloFr.alreadyRemoved("Water-polo")).toBe("Déjà supprimé : Water-polo.");
  });

  it("offer to undo a removal", () => {
    expect(waterPoloEn.undoRemoval("Water-polo")).toBe("Undo the removal of Water-polo");
    expect(waterPoloFr.undoRemoval("Water-polo")).toBe("Annuler la suppression de Water-polo");
  });

  it("ask about a long session", () => {
    expect(waterPoloEn.longSession("240 min")).toBe(
      "240 min is a long water-polo session. Save it anyway, or change the duration.",
    );
    expect(waterPoloFr.longSession("240 min")).toBe(
      "240 min, c'est une longue séance de water-polo. Enregistrez-la quand même, ou modifiez la durée.",
    );
  });
});

describe("today's texts", () => {
  it("name today", () => {
    expect(todayEn.todayOf("Monday 1 June")).toBe("Today, Monday 1 June");
    expect(todayFr.todayOf("lundi 1 juin")).toBe("Aujourd'hui, lundi 1 juin");
  });

  it("give a commitment's time", () => {
    expect(todayEn.atClock("19:00")).toBe("at 19:00");
    expect(todayFr.atClock("19:00")).toBe("à 19:00");
  });

  it("give an effort out of ten", () => {
    expect(todayEn.effortOutOf(6)).toBe("effort 6/10");
    expect(todayFr.effortOutOf(6)).toBe("effort 6/10");
  });

  it("say what was done and announced", () => {
    expect(todayEn.doneToday("Running, 45 min")).toBe("Done today: Running, 45 min.");
    expect(todayFr.doneToday("Course à pied, 45 min")).toBe(
      "Fait aujourd'hui : Course à pied, 45 min.",
    );
    expect(todayEn.announcedToday("a session")).toBe("Announced for today: a session.");
    expect(todayFr.announcedToday("une séance")).toBe("Annoncé pour aujourd'hui : une séance.");
  });

  it("give the week's intent and the session's purpose", () => {
    expect(todayEn.thisWeek("Build the base.")).toBe("This week: Build the base.");
    expect(todayFr.thisWeek("Construire le foncier.")).toBe(
      "Cette semaine : Construire le foncier.",
    );
    expect(todayEn.whyToday("Recover.")).toBe("Why today: Recover.");
    expect(todayFr.whyToday("Récupérer.")).toBe("Pourquoi aujourd'hui : Récupérer.");
  });

  it("ask about a painful area", () => {
    expect(painEn.checkIn("Ankle", null)).toBe(
      "Check-in on your Ankle, said painful, its last episode not given: how does it feel today? Once it eases, set it to watch or fine in the ",
    );
    expect(painFr.checkIn("Cheville", "lundi 1 juin")).toBe(
      "Point sur votre zone « Cheville », signalée douloureuse, dernier épisode le lundi 1 juin : comment la sentez-vous aujourd'hui ? Dès qu'elle s'apaise, passez-la à « à surveiller » ou « bien » dans la ",
    );
  });
});

describe("the week's texts", () => {
  it("name the week", () => {
    expect(weekEn.thisWeekFrom("Monday 1 June")).toBe("This week, from Monday 1 June");
    expect(weekFr.thisWeekFrom("lundi 1 juin")).toBe("Cette semaine, à partir du lundi 1 juin");
  });

  it("say which version is the plan", () => {
    expect(weekEn.version(2, "the coach")).toBe("Version 2, by the coach");
    expect(weekFr.version(2, "le coach")).toBe("Version 2, par le coach");
  });

  it("count the rules broken", () => {
    expect(weekEn.breaks(2)).toBe("Breaks 2 rules");
    expect(weekFr.breaks(1)).toBe("Enfreint 1 règle");
  });

  it("scope the goal to one sport", () => {
    expect(weekEn.sportOnly("Running")).toBe("Running only");
    expect(weekFr.sportOnly("Course à pied")).toBe("Course à pied uniquement");
  });

  it("list the days changed", () => {
    expect(weekEn.changedDays("Tue 2, Wed 3")).toBe("Changed: Tue 2, Wed 3.");
    expect(weekFr.changedDays("mar. 2, mer. 3")).toBe("Modifiés : mar. 2, mer. 3.");
  });

  it("say a version restored or refused", () => {
    expect(planningEn.restored(3)).toBe("Version 3 is the plan again.");
    expect(planningFr.restored(3)).toBe("La version 3 est de nouveau le plan.");
    expect(planningEn.restoreRefused("too much load")).toBe(
      "The previous version breaks a rule now, so it stays aside: too much load.",
    );
    expect(planningFr.restoreRefused("too much load")).toBe(
      "La version précédente enfreint désormais une règle, elle reste donc de côté : too much load.",
    );
    expect(planningEn.ruleBroken("the rest days", "Long run", "Thursday 26 November")).toBe(
      "the rest days for Long run on Thursday 26 November",
    );
    expect(planningFr.ruleBroken("les jours de repos", null, "jeudi 26 novembre")).toBe(
      "les jours de repos le jeudi 26 novembre",
    );
    expect(planningEn.ruleBroken("the shape of the plan", null, null)).toBe(
      "the shape of the plan",
    );
  });
});

describe("the season's texts", () => {
  it("say race day", () => {
    expect(seasonEn.raceDay("Marathon")).toBe("Race day: Marathon");
    expect(seasonFr.raceDay("Marathon")).toBe("Jour de course : Marathon");
  });

  it("count the days and weeks before the race", () => {
    expect(seasonEn.daysBefore(3, "Marathon")).toBe("3 days before Marathon");
    expect(seasonFr.daysBefore(1, "Marathon")).toBe("1 jour avant Marathon");
    expect(seasonEn.weeksBefore(1, "Marathon")).toBe("1 week before Marathon");
    expect(seasonFr.weeksBefore(5, "Marathon")).toBe("5 semaines avant Marathon");
  });

  it("say until when the phase lasts", () => {
    expect(seasonEn.phaseUntil("Base", "Thu 26 Nov")).toBe("Base until Thu 26 Nov");
    expect(seasonFr.phaseUntil("Foncier", "jeu. 26 nov.")).toBe("Foncier jusqu'au jeu. 26 nov.");
  });
});

describe("the weekly load's texts", () => {
  it("name a series in the legend", () => {
    expect(loadEn.legendDone("Distance on foot", "right")).toBe(
      "Distance on foot done, right axis,",
    );
    expect(loadFr.legendDone("Distance à pied", "droit")).toBe(
      "Distance à pied réalisée, axe droit,",
    );
  });

  it("name a week", () => {
    expect(loadEn.weekOf("24 Nov")).toBe("Week of 24 Nov");
    expect(loadFr.weekOf("24 nov.")).toBe("Semaine du 24 nov.");
  });

  it("say what was done against the target", () => {
    expect(loadEn.doneAgainstTarget("12 km", null)).toBe("12 km done, no plan");
    expect(loadFr.doneAgainstTarget("410", "600")).toBe("410 réalisé, objectif 600");
  });

  it("count what the chart leaves out", () => {
    expect(loadEn.unknownGap(2)).toBe(
      "2 sessions of unknown effort: their load is missing from the load line.",
    );
    expect(loadFr.unknownGap(1)).toBe(
      "1 séance d'effort inconnu : sa charge manque à la courbe de charge.",
    );
    expect(loadEn.untargetedGap(1)).toBe(
      "1 commitment without duration or intensity: missing from the targets.",
    );
    expect(loadFr.untargetedGap(2)).toBe(
      "2 engagements sans durée ni intensité : absents des objectifs.",
    );
    expect(loadEn.doneWithoutDistanceGap(1)).toBe(
      "1 session on foot done without a distance: missing from the distances done.",
    );
    expect(loadFr.doneWithoutDistanceGap(2)).toBe(
      "2 séances à pied réalisées sans distance : absentes des distances réalisées.",
    );
    expect(loadEn.plannedWithoutDistanceGap(2)).toBe(
      "2 sessions on foot planned without a distance: missing from the target distances.",
    );
    expect(loadFr.plannedWithoutDistanceGap(1)).toBe(
      "1 séance à pied prévue sans distance : absente des distances visées.",
    );
  });
});

describe("the memory's texts", () => {
  it("name the removal of a fact", () => {
    expect(memoryEn.removeFact("check-in")).toBe("Remove: check-in");
    expect(memoryFr.removeFact("point du jour")).toBe("Supprimer : point du jour");
  });
});

describe("the plurals of the daily view", () => {
  it("count activities, one in the singular and none or several as French and English do", () => {
    expect(activitiesEn.count(0, null)).toBe("0 activities");
    expect(activitiesEn.count(1, null)).toBe("1 activity");
    expect(activitiesEn.count(2, null)).toBe("2 activities");
    expect(activitiesFr.count(0, null)).toBe("0 activité");
    expect(activitiesFr.count(1, null)).toBe("1 activité");
    expect(activitiesFr.count(2, null)).toBe("2 activités");
  });

  it("count activities fetched and set aside", () => {
    expect(activitiesEn.fetched(1, "a", "b", 0)).toBe("Fetched 1 activity from a to b.");
    expect(activitiesEn.fetched(0, "a", "b", 0)).toBe("Fetched 0 activities from a to b.");
    expect(activitiesFr.fetched(1, "a", "b", 1)).toBe(
      "1 activité récupérée du a au b, 1 écartée pour des mesures impossibles.",
    );
    expect(activitiesFr.fetched(2, "a", "b", 2)).toBe(
      "2 activités récupérées du a au b, 2 écartées pour des mesures impossibles.",
    );
  });

  it("count the rules a week breaks", () => {
    expect(weekEn.breaks(1)).toBe("Breaks 1 rule");
    expect(weekEn.breaks(2)).toBe("Breaks 2 rules");
    expect(weekFr.breaks(1)).toBe("Enfreint 1 règle");
    expect(weekFr.breaks(2)).toBe("Enfreint 2 règles");
  });

  it("count the days and weeks before a race", () => {
    expect(seasonEn.daysBefore(1, "R")).toBe("1 day before R");
    expect(seasonEn.daysBefore(2, "R")).toBe("2 days before R");
    expect(seasonFr.daysBefore(1, "R")).toBe("1 jour avant R");
    expect(seasonFr.daysBefore(2, "R")).toBe("2 jours avant R");
    expect(seasonEn.weeksBefore(1, "R")).toBe("1 week before R");
    expect(seasonFr.weeksBefore(2, "R")).toBe("2 semaines avant R");
  });

  it("title a point of the load chart", () => {
    expect(loadEn.weekPoint("Week of 24 Nov", "410 done")).toBe("Week of 24 Nov: 410 done");
    expect(loadFr.weekPoint("Semaine du 24 nov.", "410 réalisé")).toBe(
      "Semaine du 24 nov. : 410 réalisé",
    );
  });

  it("count what the load line misses", () => {
    expect(loadEn.unknownGap(1)).toMatch(/^1 session of unknown effort/);
    expect(loadEn.unknownGap(2)).toMatch(/^2 sessions of unknown effort/);
    expect(loadFr.unknownGap(1)).toMatch(/^1 séance d'effort inconnu : sa charge/);
    expect(loadFr.unknownGap(2)).toMatch(/^2 séances d'effort inconnu : leur charge/);
    expect(loadEn.untargetedGap(2)).toMatch(/^2 commitments without/);
    expect(loadFr.untargetedGap(1)).toMatch(/^1 engagement sans durée ni intensité : absent /);
    expect(loadEn.doneWithoutDistanceGap(1)).toMatch(/^1 session on foot done/);
    expect(loadFr.doneWithoutDistanceGap(2)).toMatch(/^2 séances à pied réalisées/);
    expect(loadEn.plannedWithoutDistanceGap(2)).toMatch(/^2 sessions on foot planned/);
    expect(loadFr.plannedWithoutDistanceGap(1)).toMatch(/^1 séance à pied prévue/);
  });
});
