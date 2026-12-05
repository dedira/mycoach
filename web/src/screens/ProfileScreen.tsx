/**
 * The profile page: what the coach reads about the athlete, by section, read-only. A
 * section that cannot show a value says why in its place and leaves the others showing.
 */
import { api, PROFILE_PATH } from "@/api/client";
import { ReadProblem } from "@/components/ReadProblem";
import {
  AthleteSports,
  Constraints,
  Goals,
  Morphology,
  Performance,
  ProfileSection,
} from "@/profile/ProfileSections";
import { TrainingZones } from "@/profile/TrainingZones";
import { EditableSection } from "@/profile/EditableSection";
import { MorphologyForm } from "@/profile/MorphologyForm";
import { ConstraintsForm } from "@/profile/ConstraintsForm";
import { GoalsForm } from "@/profile/GoalsForm";
import { Health } from "@/profile/Health";
import { HealthForm } from "@/profile/HealthForm";
import { Interaction } from "@/profile/Interaction";
import { InteractionForm } from "@/profile/InteractionForm";
import { PerformanceForm } from "@/profile/PerformanceForm";
import { SportsForm } from "@/profile/SportsForm";
import { useMessages } from "@/i18n/LanguageProvider";

import { SCREEN_MESSAGES } from "./messages";

/**
 * Show every section of the profile, in order.
 *
 * @returns The page.
 */
export function ProfileScreen() {
  const messages = useMessages(SCREEN_MESSAGES);
  const profile = api.useQuery("get", PROFILE_PATH);
  const { data } = profile;
  return (
    <div className="mx-auto flex max-w-[900px] flex-col gap-4 px-6 pt-5 pb-7">
      <h2 className="m-0 text-lg font-bold">{messages.yourProfile}</h2>
      <p className="m-0 text-sm text-muted-foreground">{messages.profileIntro}</p>
      {profile.isPending && (
        <p className="m-0 text-sm text-muted-foreground">{messages.loadingProfile}</p>
      )}
      <ReadProblem read={profile} />
      {data !== undefined && (
        <>
          <EditableSection
            title={messages.profileSection}
            view={<AthleteSports section={data.profile} />}
            form={(close) => <SportsForm section={data.profile} onClose={close} />}
          />
          <EditableSection
            title={messages.morphologySection}
            view={<Morphology section={data.morphology} />}
            form={(close) => <MorphologyForm section={data.morphology} onClose={close} />}
          />
          <EditableSection
            title={messages.performanceSection}
            view={<Performance section={data.performance} />}
            form={(close) => <PerformanceForm section={data.performance} onClose={close} />}
          />
          <ProfileSection title={messages.trainingZonesSection}>
            <TrainingZones section={data.training_zones} />
          </ProfileSection>
          <EditableSection
            title={messages.goalsSection}
            view={<Goals section={data.goals} />}
            form={(close) => <GoalsForm section={data.goals} onClose={close} />}
          />
          <EditableSection
            title={messages.constraintsSection}
            view={<Constraints section={data.constraints} />}
            form={(close) => <ConstraintsForm section={data.constraints} onClose={close} />}
          />
          <EditableSection
            title={messages.healthSection}
            view={<Health section={data.health} />}
            form={(close) => <HealthForm section={data.health} onClose={close} />}
          />
          <EditableSection
            title={messages.interactionSection}
            view={<Interaction section={data.interaction} />}
            form={(close) => <InteractionForm section={data.interaction} onClose={close} />}
          />
        </>
      )}
    </div>
  );
}
