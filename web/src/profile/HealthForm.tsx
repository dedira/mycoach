/**
 * The form of the Health section: each body area at risk, its history, how it is now and
 * the day of its last episode. Areas are added and removed; the section is saved whole.
 */
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, PROFILE_HEALTH_PATH, PROFILE_PATH } from "@/api/client";
import type { components } from "@/api/schema";
import { ProblemMessage } from "@/components/ProblemMessage";
import { Button } from "@/components/ui/button";
import { isoDay } from "@/daily/days";

import { SaveOrCancel } from "./EditableSection";
import { BODY_AREA_NAMES, HEALTH_STATUS_NAMES } from "./labels";

type HealthSection = components["schemas"]["HealthSection"];
type BodyArea = components["schemas"]["BodyArea"];
type HealthStatus = components["schemas"]["HealthStatus"];
type RiskArea = components["schemas"]["RiskArea"];

/** Said when an area has no history. */
const AREA_WITHOUT_HISTORY = "Each body area needs its history.";

/** Said when an area is listed twice. */
const AREA_TWICE = "Each body area is listed once.";

/** Longest history of an area, in characters, as `HISTORY_MAX_LENGTH` of `athlete_health` in the API accepts it. */
const HISTORY_MAX_LENGTH = 200;

/** The status an area added starts with. */
const NEW_STATUS: HealthStatus = "fine";

/** Classes of an input of the form. */
const INPUT_CLASS = "h-8 rounded-md border border-border bg-card px-2 text-sm";

/** An area as typed, with the key of its row. */
interface AreaDraft {
  /** Key of its row, never reused. */
  readonly key: number;
  /** The body area. */
  readonly area: BodyArea;
  /** What happened to it, as typed. */
  readonly history: string;
  /** How it is now. */
  readonly status: HealthStatus;
  /** Its last episode, `YYYY-MM-DD`, empty when not said. */
  readonly lastEpisode: string;
}

/**
 * Tell whether a value of a select names a body area.
 *
 * @param value - The value chosen.
 * @returns True for an area.
 */
function isArea(value: string): value is BodyArea {
  return Object.hasOwn(BODY_AREA_NAMES, value);
}

/**
 * Tell whether a value of a select names a status.
 *
 * @param value - The value chosen.
 * @returns True for a status.
 */
function isStatus(value: string): value is HealthStatus {
  return Object.hasOwn(HEALTH_STATUS_NAMES, value);
}

/**
 * List the areas as the API reads them.
 *
 * @param drafts - The areas as typed.
 * @returns The areas.
 */
function areasOf(drafts: readonly AreaDraft[]): RiskArea[] {
  return drafts.map((draft) => ({
    area: draft.area,
    history: draft.history.trim(),
    status: draft.status,
    last_episode: draft.lastEpisode === "" ? null : draft.lastEpisode,
  }));
}

/**
 * Edit the body areas at risk.
 *
 * @param props - What the form starts from.
 * @param props.section - The section as the API gives it.
 * @param props.onClose - Closes the form.
 * @returns The form.
 */
export function HealthForm({
  section,
  onClose,
}: {
  readonly section: HealthSection;
  readonly onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [drafts, setDrafts] = useState<readonly AreaDraft[]>(() =>
    section.areas.map((entry, index) => ({
      key: index,
      area: entry.area,
      history: entry.history,
      status: entry.status,
      lastEpisode: entry.last_episode ?? "",
    })),
  );
  const [nextKey, setNextKey] = useState(section.areas.length);
  const save = api.useMutation("put", PROFILE_HEALTH_PATH, {
    /**
     * Show the profile the API answers, and close the form.
     *
     * @param profile - The profile read again after the save.
     */
    onSuccess: (profile) => {
      queryClient.setQueryData(api.queryOptions("get", PROFILE_PATH).queryKey, profile);
      onClose();
    },
  });
  /**
   * Change some fields of one area.
   *
   * @param key - Which area.
   * @param part - The fields changed.
   */
  const change = (key: number, part: Partial<AreaDraft>) => {
    setDrafts((current) => current.map((d) => (d.key === key ? { ...d, ...part } : d)));
  };
  const listed = drafts.map((draft) => draft.area);
  const unlisted = (Object.keys(BODY_AREA_NAMES) as BodyArea[]).filter(
    (area) => !listed.includes(area),
  );
  const isEveryHistorySaid = drafts.every((draft) => draft.history.trim() !== "");
  const isEachOnce = new Set(listed).size === listed.length;
  return (
    <form
      aria-label="Health"
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate({ body: { areas: areasOf(drafts) } });
      }}
    >
      <fieldset disabled={save.isPending} className="m-0 flex flex-col gap-2 border-0 p-0">
        {drafts.map((draft, index) => {
          const title = `Body area ${String(index + 1)}`;
          return (
            <fieldset
              key={draft.key}
              aria-label={title}
              className="m-0 flex flex-wrap items-center gap-2 rounded-md border border-border p-2 text-sm"
            >
              <legend className="px-1 text-xs text-muted-foreground">{title}</legend>
              <label className="flex items-center gap-1">
                Area
                <select
                  value={draft.area}
                  onChange={(event) => {
                    const chosen = event.target.value;
                    if (isArea(chosen)) {
                      change(draft.key, { area: chosen });
                    }
                  }}
                  className={INPUT_CLASS}
                >
                  {Object.entries(BODY_AREA_NAMES).map(([area, name]) => (
                    <option key={area} value={area}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex items-center gap-1">
                History
                <input
                  type="text"
                  maxLength={HISTORY_MAX_LENGTH}
                  value={draft.history}
                  onChange={(event) => {
                    change(draft.key, { history: event.target.value });
                  }}
                  className={`${INPUT_CLASS} w-48`}
                />
              </label>
              <label className="flex items-center gap-1">
                Status
                <select
                  value={draft.status}
                  onChange={(event) => {
                    const chosen = event.target.value;
                    if (isStatus(chosen)) {
                      change(draft.key, { status: chosen });
                    }
                  }}
                  className={INPUT_CLASS}
                >
                  {Object.entries(HEALTH_STATUS_NAMES).map(([status, name]) => (
                    <option key={status} value={status}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex items-center gap-1">
                Last episode
                <input
                  type="date"
                  max={isoDay(new Date())}
                  value={draft.lastEpisode}
                  onChange={(event) => {
                    change(draft.key, { lastEpisode: event.target.value });
                  }}
                  className={INPUT_CLASS}
                />
              </label>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                aria-label={`Remove ${title}`}
                onClick={() => {
                  setDrafts((current) => current.filter((kept) => kept.key !== draft.key));
                }}
              >
                Remove
              </Button>
            </fieldset>
          );
        })}
        <div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={unlisted.length === 0}
            onClick={() => {
              const [area] = unlisted;
              if (area !== undefined) {
                setDrafts((current) => [
                  ...current,
                  { key: nextKey, area, history: "", status: NEW_STATUS, lastEpisode: "" },
                ]);
                setNextKey(nextKey + 1);
              }
            }}
          >
            Add a body area
          </Button>
        </div>
      </fieldset>
      {!isEveryHistorySaid && (
        <p className="m-0 text-sm text-muted-foreground">{AREA_WITHOUT_HISTORY}</p>
      )}
      {!isEachOnce && <p className="m-0 text-sm text-muted-foreground">{AREA_TWICE}</p>}
      <SaveOrCancel
        canSave={isEveryHistorySaid && isEachOnce}
        isSaving={save.isPending}
        onCancel={onClose}
      />
      {save.isError && <ProblemMessage error={save.error} />}
    </form>
  );
}
