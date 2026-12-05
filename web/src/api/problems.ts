/**
 * The app's words for each problem the API answers with, by its code, with the values it
 * names written in the language of the app.
 */
import type { Formats } from "../format";
import { catalogue } from "../i18n/catalogue";

import type { Problem } from "./errors";
import type { components } from "./schema";

type ProblemCode = components["schemas"]["ProblemCode"];
type SourceStep = components["schemas"]["SourceStep"];

/**
 * What a problem names, written. The API gives each code the values its words use; the
 * others are empty.
 */
export interface WrittenValues {
  /** The things concerned, as one list in words. */
  readonly names: string;
  /** The first day concerned, in words. */
  readonly first: string;
  /** The last day concerned, in words. */
  readonly last: string;
  /** The day the problem was met on, in words. */
  readonly today: string;
  /** A count, in figures. */
  readonly count: string;
  /** The limit it breaks, in figures. */
  readonly limit: string;
  /** The activity source, by its name. */
  readonly source: string;
  /** The step of a fetch it failed at, in words. */
  readonly step: string;
}

/**
 * A problem the app words itself. A request the server cannot read is the exception: its
 * detail names the field and the server's reason, still in English.
 */
export type WordedCode = Exclude<ProblemCode, typeof REQUEST_INVALID>;

/** The code of a request the server cannot read, whose detail the app shows as it comes. */
export const REQUEST_INVALID = "request_invalid" satisfies ProblemCode;

/**
 * The words of each problem, in one language: a text, or a text built from the values the
 * problem names.
 */
export type ProblemMessages = Readonly<
  Record<WordedCode, string | ((values: WrittenValues) => string)>
>;

/** Each step of a fetch from the activity source, in each language. */
export const SOURCE_STEP_NAMES = catalogue<Readonly<Record<SourceStep, string>>>(
  {
    key_exchange: "key exchange",
    activity_search: "activity search",
    activity_download: "activity download",
  },
  {
    key_exchange: "échange de la clé",
    activity_search: "recherche des activités",
    activity_download: "téléchargement d'une activité",
  },
);

/** The words of each problem the API answers with, in each language. */
export const PROBLEM_MESSAGES = catalogue<ProblemMessages>(
  {
    activity_unknown: "This activity is no longer recorded: read the list again.",
    brief_session_unknown: "This session is no longer in today's plan: read today again.",
    busy: "The coach is busy writing: try again in a moment.",
    configuration: "The server cannot read its files or settings: see its log.",
    constraints_changed: "The constraints changed while they were being written: try again.",
    debrief_activity_unknown: "This activity cannot be rated: it is not recorded.",
    fact_reference_unknown: "This reference names no single recorded fact.",
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    fetch_after_today: (values) =>
      `The last day, ${values.last}, is after today, ${values.today}: no activity yet.`,
    fetch_window_invalid: "These days cannot be fetched.",
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    fetch_window_reversed: (values) =>
      `The first day, ${values.first}, comes after the last day, ${values.last}: swap or change them.`,
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    fetch_window_too_long: (values) =>
      `From ${values.first} to ${values.last} is ${values.count} days, more than ${values.limit}: fetch it in parts.`,
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    future_day: (values) => {
      const when = values.names || values.first;
      return when === "" ? "A day cannot be after today." : `${when}: a day cannot be after today.`;
    },
    internal: "The server failed: see its log.",
    job_identifier_taken: "Another request already has this identifier.",
    job_interrupted: "The server stopped before this request ended: ask again.",
    job_pending: "A request of this kind for other inputs is under way: ask again once it ends.",
    job_unknown: "No such request was made yet.",
    journal_changed: "The recorded facts changed meanwhile: read them again.",
    memory_conflict: "This change contradicts the rest of the memory.",
    memory_reference_unknown: "This proposal is no longer pending.",
    message_processed: "This message was already processed: its facts are in the list.",
    model_answer_invalid: "The coach's model gave an answer the app cannot use.",
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    model_budget_spent: (values) =>
      values.count === "" || values.limit === ""
        ? "The monthly token budget is spent."
        : `The monthly token budget is spent: ${values.count} of ${values.limit} tokens.`,
    model_failed: "The coach's model failed.",
    model_key_refused: "The coach's model refused its key.",
    model_rate_limited: "The coach's model is asked too often: try again later.",
    model_unavailable: "The coach's model cannot be reached for now: try again later.",
    no_earlier_version: "This week has no earlier version to restore.",
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    past_race: (values) => `${values.names}: a race cannot be added or moved before today.`,
    plan_restored:
      "You restored a version of this week meanwhile: the coach's new one is not stored, ask again to replan it.",
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    profile_file_unreadable: (values) =>
      `${values.names} cannot be read: fix the file before saving this section.`,
    proposal_decided: "This proposal was already decided.",
    removal_unknown: "This removal is no longer known.",
    reported_session_unknown: "This water-polo session is no longer listed.",
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    source_failed: (values) =>
      values.step === ""
        ? `${sourceOf(values, "The activity source")} failed: try again later.`
        : `${sourceOf(values, "The activity source")} failed during the ${values.step}: try again later.`,
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    source_key_refused: (values) =>
      `${sourceOf(values, "The activity source")} refused the personal API key${values.step === "" ? "" : ` during the ${values.step}`}: create a new key and put it in the settings.`,
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    source_rate_limited: (values) =>
      `${sourceOf(values, "The activity source")} is asked too often${values.step === "" ? "" : ` (${values.step})`}: try again later.`,
    tap_reused: "This tap already recorded something else: tap again.",
    version_changed: "The plan of this week changed meanwhile: read the week again.",
    version_unknown: "This version of the week does not exist.",
    week_over: "No day of this week is left to plan: plan next week instead.",
    week_started: "The days to plan moved while the coach worked: ask again.",
  },
  {
    activity_unknown: "Cette activité n'est plus enregistrée : relisez la liste.",
    brief_session_unknown: "Cette séance n'est plus dans le plan du jour : relisez la journée.",
    busy: "Le coach est occupé à écrire : réessayez dans un instant.",
    configuration:
      "Le serveur ne peut pas lire ses fichiers ou ses réglages : consultez son journal.",
    constraints_changed: "Les contraintes ont changé pendant leur écriture : réessayez.",
    debrief_activity_unknown: "Cette activité ne peut pas être notée : elle n'est pas enregistrée.",
    fact_reference_unknown: "Cette référence ne désigne aucune information enregistrée unique.",
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    fetch_after_today: (values) =>
      `Le dernier jour, ${values.last}, est après aujourd'hui, ${values.today} : aucune activité pour l'instant.`,
    fetch_window_invalid: "Ces jours ne peuvent pas être récupérés.",
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    fetch_window_reversed: (values) =>
      `Le premier jour, ${values.first}, vient après le dernier, ${values.last} : inversez-les ou changez-les.`,
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    fetch_window_too_long: (values) =>
      `Du ${values.first} au ${values.last}, il y a ${values.count} jours, plus de ${values.limit} : récupérez-les en plusieurs fois.`,
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    future_day: (values) => {
      const when = values.names || values.first;
      return when === ""
        ? "Une date ne peut pas être après aujourd'hui."
        : `${when} : une date ne peut pas être après aujourd'hui.`;
    },
    internal: "Le serveur a rencontré une erreur : consultez son journal.",
    job_identifier_taken: "Une autre demande a déjà cet identifiant.",
    job_interrupted: "Le serveur s'est arrêté avant la fin de cette demande : redemandez.",
    job_pending:
      "Une demande de ce type pour d'autres données est en cours : redemandez une fois qu'elle sera terminée.",
    job_unknown: "Aucune demande de ce type n'a encore été faite.",
    journal_changed: "Les informations enregistrées ont changé entre-temps : relisez-les.",
    memory_conflict: "Ce changement contredit le reste de la mémoire.",
    memory_reference_unknown: "Cette proposition n'est plus en attente.",
    message_processed: "Ce message a déjà été traité : ses informations sont dans la liste.",
    model_answer_invalid:
      "Le modèle du coach a donné une réponse que l'application ne peut pas utiliser.",
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    model_budget_spent: (values) =>
      values.count === "" || values.limit === ""
        ? "Le budget mensuel de jetons est épuisé."
        : `Le budget mensuel de jetons est épuisé : ${values.count} sur ${values.limit} jetons.`,
    model_failed: "Le modèle du coach a échoué.",
    model_key_refused: "Le modèle du coach a refusé sa clé.",
    model_rate_limited: "Le modèle du coach est trop sollicité : réessayez plus tard.",
    model_unavailable: "Le modèle du coach est injoignable pour l'instant : réessayez plus tard.",
    no_earlier_version: "Cette semaine n'a pas de version antérieure à restaurer.",
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    past_race: (values) =>
      `${values.names} : une course ne peut pas être ajoutée ou déplacée avant aujourd'hui.`,
    plan_restored:
      "Vous avez restauré une version de cette semaine entre-temps : la nouvelle du coach n'est pas enregistrée, redemandez-la.",
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    profile_file_unreadable: (values) =>
      `${values.names} est illisible : corrigez le fichier avant d'enregistrer cette section.`,
    proposal_decided: "Cette proposition a déjà été tranchée.",
    removal_unknown: "Cette suppression n'est plus connue.",
    reported_session_unknown: "Cette séance de water-polo n'est plus dans la liste.",
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    source_failed: (values) =>
      `${sourceOf(values, "La source des activités")} a rencontré une erreur${values.step === "" ? "" : ` pendant l'étape « ${values.step} »`} : réessayez plus tard.`,
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    source_key_refused: (values) =>
      `${sourceOf(values, "La source des activités")} a refusé la clé d'API personnelle${values.step === "" ? "" : ` pendant l'étape « ${values.step} »`} : créez une nouvelle clé et mettez-la dans les réglages.`,
    /**
     * @param values - What the problem names, written.
     * @returns The text.
     */
    source_rate_limited: (values) =>
      `${sourceOf(values, "La source des activités")} est trop sollicitée${values.step === "" ? "" : ` (${values.step})`} : réessayez plus tard.`,
    tap_reused: "Cette saisie a déjà enregistré autre chose : recommencez.",
    version_changed: "Le plan de cette semaine a changé entre-temps : relisez la semaine.",
    version_unknown: "Cette version de la semaine n'existe pas.",
    week_over:
      "Il ne reste aucun jour à planifier cette semaine : planifiez plutôt la semaine prochaine.",
    week_started: "Les jours à planifier ont changé pendant le travail du coach : redemandez.",
  },
);

/**
 * Write the values a problem names, in the language of the app.
 *
 * @param problem - The problem.
 * @param formats - The formats of the app's language.
 * @param steps - The name of each step of a fetch, in the app's language.
 * @returns The values, written.
 */
export function writtenValues(
  problem: Problem,
  formats: Formats,
  steps: (typeof SOURCE_STEP_NAMES)["en"],
): WrittenValues {
  const { values } = problem;
  return {
    names: formats.formatList(values.names),
    first: dayOf(values.first, formats),
    last: dayOf(values.last, formats),
    today: dayOf(values.today, formats),
    count: figureOf(values.count, formats),
    limit: figureOf(values.limit, formats),
    source: values.source ?? "",
    step: values.step == null || !Object.hasOwn(steps, values.step) ? "" : steps[values.step],
  };
}

/**
 * Write a day the problem names, none when it names no day.
 *
 * @param day - The day, `YYYY-MM-DD`, when given.
 * @param formats - The formats of the app's language.
 * @returns The day in words, empty when not given.
 */
function dayOf(day: string | null | undefined, formats: Formats): string {
  return day == null ? "" : formats.formatDay(day);
}

/**
 * Write a figure the problem names, none when it names no figure.
 *
 * @param figure - The figure, when given.
 * @param formats - The formats of the app's language.
 * @returns The figure, empty when not given.
 */
function figureOf(figure: number | null | undefined, formats: Formats): string {
  return figure == null ? "" : formats.formatCount(figure);
}

/**
 * Name the activity source a problem names, or say it in general when an older answer
 * does not name it.
 *
 * @param values - What the problem names, written.
 * @param general - The activity source in general, in the app's language.
 * @returns The source's name.
 */
function sourceOf(values: WrittenValues, general: string): string {
  return values.source === "" ? general : values.source;
}
