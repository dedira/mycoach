/**
 * The strip of the current week: the goal of the week, each day's planned sessions and
 * fixed commitments with their effort band, length and distance, the brief of each
 * session from today on, whether the week passes the rules, and the buttons that ask the
 * coach to replan the rest of it or to plan next week; once replanned, the days changed
 * and the coach's reason. Which version is the plan and who made it, and, once there is
 * an earlier one, the button that restores it.
 */
import { useState } from "react";

import { api, CURRENT_WEEK, WEEK_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { ReadProblem } from "@/components/ReadProblem";
import { EffortBadge, REST, type Tone } from "@/components/EffortBadge";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { DISPLAY_LOCALE, formatKilometres, formatMinutes, parseDay } from "@/format";
import { cn } from "@/lib/utils";

import { isoDay, weekDays } from "./days";
import { PlanNextWeek } from "./PlanNextWeek";
import { ReplanThisWeek, type Replanned } from "./ReplanThisWeek";
import { RestorePrevious } from "./RestorePrevious";

type PlannedWeek = components["schemas"]["PlannedWeek"];
type PlanAuthor = components["schemas"]["PlanAuthor"];

/** Who made a version, as the strip says it. */
const AUTHOR_NAMES: Readonly<Record<PlanAuthor, string>> = {
  coach: "the coach",
  athlete: "you",
};

/** The first version of a week, which has none before it to restore. */
const FIRST_VERSION = 1;
type WeekGoal = components["schemas"]["WeekGoal"];

/** One line of a day: a planned session or a fixed commitment. */
interface DayItem {
  /** Its name. */
  readonly name: string;
  /** Its duration, and distance when planned, as shown. */
  readonly detail: string;
  /** Its effort band, as the API gives it; `null` when unknown. */
  readonly tone: Tone | null;
  /** The zone, shown beside the band. */
  readonly zone: string | undefined;
  /** What the session is for and how to run it, shown from today on; `null` otherwise. */
  readonly brief: string | null;
}

/** The athlete's word for each energy system a week can be built around. */
const ENERGY_SYSTEM_NAMES: Readonly<Record<WeekGoal["energy_system"], string>> = {
  aerobic: "Aerobic",
  anaerobic_lactic: "Anaerobic lactic",
  anaerobic_alactic: "Anaerobic alactic",
};

/** The athlete's word for each sport a week can target. */
const SPORT_NAMES: Readonly<Record<NonNullable<WeekGoal["sport"]>, string>> = {
  running: "Running",
  trail_running: "Trail running",
  hiking: "Hiking",
  road_cycling: "Road cycling",
  mountain_biking: "Mountain biking",
  indoor_cycling: "Indoor cycling",
  swimming: "Swimming",
  water_polo: "Water-polo",
  strength: "Strength",
  other: "Other sport",
};

/** Said of a week that works its energy system across sports. */
const GENERAL = "General";

/** How a day is named in the strip, such as "Thu 26". */
const DAY_LABEL = new Intl.DateTimeFormat(DISPLAY_LOCALE, { weekday: "short", day: "numeric" });

/**
 * Show the current week.
 *
 * @returns The strip.
 */
export function WeekStrip() {
  const week = api.useQuery("get", WEEK_PATH, {
    params: { path: { week: CURRENT_WEEK } },
  });
  const [replanned, setReplanned] = useState<Replanned | null>(null);
  return (
    <Card aria-labelledby="week-title">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="week-title" className="m-0 text-[15px] font-semibold">
          {week.data === undefined ? "This week" : `This week, from ${week.data.week_start}`}
        </h2>
        <div className="flex flex-wrap items-center gap-3">
          {week.data !== undefined && <Verdict week={week.data} />}
          <ReplanThisWeek
            planVersion={week.data?.checked?.stored.version ?? null}
            onReplanned={setReplanned}
          />
          <PlanNextWeek />
        </div>
      </div>
      {week.isPending && <p className="m-0 text-sm text-muted-foreground">Loading the week.</p>}
      <ReadProblem read={week} />
      {week.data?.checked != null && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs text-muted-foreground">
            Version {String(week.data.checked.stored.version)}, by{" "}
            {AUTHOR_NAMES[week.data.checked.stored.author]}
          </span>
          {week.data.checked.stored.version > FIRST_VERSION && (
            <RestorePrevious
              key={week.data.checked.stored.version}
              replaces={week.data.checked.stored.version}
              onRestored={() => {
                setReplanned(null);
              }}
            />
          )}
        </div>
      )}
      {week.data?.checked != null && <Goal goal={week.data.checked.stored.plan.goal ?? null} />}
      {replanned !== null && <Changes replanned={replanned} />}
      {week.data !== undefined && (
        <Days week={week.data} changedDays={new Set(replanned?.changedDays ?? [])} />
      )}
    </Card>
  );
}

/**
 * Say whether the week passes every rule.
 *
 * @param props - The week.
 * @param props.week - The planned week and its checks.
 * @returns The verdict, or nothing when the week has no plan.
 */
function Verdict({ week }: { readonly week: PlannedWeek }) {
  const { checked } = week;
  if (checked === null) {
    return null;
  }
  const broken = new Set(checked.report.violations.map((finding) => finding.check)).size;
  const isClean = broken === 0;
  return (
    <span className={cn("text-xs", isClean ? "text-moderate-ink" : "text-maximal-ink")}>
      {isClean ? "Passes every rule" : `Breaks ${String(broken)} rule${broken === 1 ? "" : "s"}`}
    </span>
  );
}

/**
 * Show what the week is for: the energy system it works, general or for one sport, and
 * the coach's summary.
 *
 * @param props - The goal.
 * @param props.goal - The plan's goal; `null` for a plan stored before plans had one,
 * which the API leaves out.
 * @returns The goal.
 */
function Goal({ goal }: { readonly goal: WeekGoal | null }) {
  if (goal === null) {
    return (
      <p className="m-0 text-sm text-muted-foreground">
        No goal for this week: its plan was made before the coach stated one.
      </p>
    );
  }
  const scope = goal.sport === null ? GENERAL : `${SPORT_NAMES[goal.sport]} only`;
  return (
    <div
      role="group"
      aria-label="Goal of the week"
      className="flex flex-col gap-1.5 rounded-lg border border-border bg-muted/50 px-3 py-2.5"
    >
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="mr-1 text-xs font-semibold text-zinc-700">Goal of the week</span>
        <Badge className="bg-primary text-primary-foreground">
          {ENERGY_SYSTEM_NAMES[goal.energy_system]}
        </Badge>
        <Badge className="border border-border bg-card text-zinc-700">{scope}</Badge>
      </div>
      <p className="m-0 text-sm leading-relaxed">{goal.summary}</p>
    </div>
  );
}

/**
 * Say which days the coach changed in the rest of the week, and why.
 *
 * @param props - The new version.
 * @param props.replanned - The days changed and the coach's reason.
 * @returns The changes.
 */
function Changes({ replanned }: { readonly replanned: Replanned }) {
  const days = replanned.changedDays.map((day) => DAY_LABEL.format(parseDay(day)));
  return (
    <p className="m-0 text-sm">
      {days.length === 0 ? "No day changed." : `Changed: ${days.join(", ")}.`}{" "}
      <span className="text-muted-foreground">{replanned.rationale}</span>
    </p>
  );
}

/**
 * Show the seven days of the week, today framed, the days just changed marked.
 *
 * @param props - The week.
 * @param props.week - The planned week.
 * @param props.changedDays - Days whose sessions the coach just changed.
 * @returns The days.
 */
function Days({
  week,
  changedDays,
}: {
  readonly week: PlannedWeek;
  readonly changedDays: ReadonlySet<string>;
}) {
  const plan = week.checked?.stored.plan;
  const hasPlan = plan !== undefined;
  const bands = new Map(week.zone_bands.map((zoneBand) => [zoneBand.zone, zoneBand.band]));
  const today = isoDay(new Date());
  const days = weekDays(week.week_start).map((day) => {
    const isComing = day >= today;
    const sessions: DayItem[] = (plan?.sessions ?? [])
      .filter((session) => session.day === day)
      .map((session) => ({
        name: session.title,
        detail: lengthOf(session),
        tone: bands.get(session.zone) ?? null,
        zone: `zone ${String(session.zone)}`,
        brief: isComing ? session.description : null,
      }));
    const commitments: DayItem[] = (plan?.commitments ?? [])
      .filter((commitment) => commitment.day === day)
      .map((commitment) => ({
        name: commitment.name,
        detail:
          commitment.duration_minutes === null
            ? "fixed"
            : formatMinutes(commitment.duration_minutes),
        tone: commitment.intensity,
        zone: undefined,
        brief: null,
      }));
    return {
      day,
      items: [...commitments, ...sessions],
      isToday: day === today,
      isChanged: changedDays.has(day),
    };
  });
  if (!hasPlan) {
    return <p className="m-0 text-sm text-muted-foreground">No plan for this week yet.</p>;
  }
  return (
    <ul className="m-0 grid list-none grid-cols-[repeat(auto-fit,minmax(150px,1fr))] gap-2 p-0">
      {days.map(({ day, items, isToday, isChanged }) => (
        <li
          key={day}
          aria-current={isToday ? "date" : undefined}
          className={cn(
            "flex flex-col gap-2.5 rounded-lg border p-3",
            isToday ? "border-primary bg-background" : "border-border bg-card",
          )}
        >
          <div className="flex items-baseline justify-between">
            <span className="text-xs font-semibold text-muted-foreground">
              {DAY_LABEL.format(parseDay(day))}
            </span>
            {isChanged && <span className="text-[11px] text-moderate-ink">Changed</span>}
            {isToday && <span className="text-[11px] font-semibold">Today</span>}
          </div>
          {items.length === 0 && <EffortBadge tone={REST} />}
          {items.map((item, position) => (
            <div key={position} className="flex flex-col gap-1">
              <span className="text-[13px] font-semibold">{item.name}</span>
              <span className="text-xs text-muted-foreground">{item.detail}</span>
              {item.tone !== null && (
                <EffortBadge
                  tone={item.tone}
                  {...(item.zone === undefined ? {} : { suffix: item.zone })}
                />
              )}
              {item.brief !== null && (
                <p className="m-0 text-xs leading-relaxed text-zinc-700">{item.brief}</p>
              )}
            </div>
          ))}
        </li>
      ))}
    </ul>
  );
}

/**
 * Write the length of a planned session: its duration, and its distance when planned.
 *
 * @param session - The session.
 * @returns The length, such as "50 min · 8.0 km".
 */
function lengthOf(session: components["schemas"]["PlannedSession"]): string {
  const { distance_km: kilometres } = session;
  const hasDistance = kilometres !== null;
  const parts = [formatMinutes(session.duration_minutes)];
  if (hasDistance) {
    parts.push(formatKilometres(kilometres));
  }
  return parts.join(" · ");
}
