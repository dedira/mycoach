/**
 * The app's own texts of the screens: the chat, the profile and the address that leads
 * nowhere.
 */
import { catalogue } from "../i18n/catalogue";

/** What the screens say, in each language. */
export const SCREEN_MESSAGES = catalogue(
  {
    chat: "Chat",
    messageLabel: "Message to the coach",
    messagePlaceholder: "Write to the coach: a session, how you feel, a change of plan",
    mayHaveArrived:
      "Your earlier message may already be with the coach: sending these words makes a new message.",
    send: "Send",
    sendAgain: "Send again",
    nothingHere: "Nothing here",
    noScreen: "This address leads to no screen.",
    backToToday: "Back to today",
    yourProfile: "Your profile",
    profileIntro: "What the coach reads about you, by section.",
    loadingProfile: "Loading the profile.",
    profileSection: "Profile",
    morphologySection: "Morphology",
    performanceSection: "Performance",
    trainingZonesSection: "Training zones",
    goalsSection: "Goals",
    constraintsSection: "Constraints and availability",
    healthSection: "Health",
    interactionSection: "Interaction preferences",
  },
  {
    chat: "Discussion",
    messageLabel: "Message au coach",
    messagePlaceholder: "Écrivez au coach : une séance, votre ressenti, un changement de programme",
    mayHaveArrived:
      "Votre message précédent est peut-être déjà arrivé au coach : envoyer ces mots crée un nouveau message.",
    send: "Envoyer",
    sendAgain: "Renvoyer",
    nothingHere: "Rien ici",
    noScreen: "Cette adresse ne mène à aucun écran.",
    backToToday: "Retour à aujourd'hui",
    yourProfile: "Votre profil",
    profileIntro: "Ce que le coach lit à votre sujet, par section.",
    loadingProfile: "Chargement du profil.",
    profileSection: "Profil",
    morphologySection: "Morphologie",
    performanceSection: "Performances",
    trainingZonesSection: "Zones d'entraînement",
    goalsSection: "Objectifs",
    constraintsSection: "Contraintes et disponibilités",
    healthSection: "Santé",
    interactionSection: "Préférences d'échange",
  },
);
