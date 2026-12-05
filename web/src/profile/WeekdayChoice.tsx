/**
 * A choice of weekdays, one box each, Monday first.
 */
import type { components } from "@/api/schema";
import { useFormat } from "@/format";

import { WEEK } from "./constraintsDraft";

type Weekday = components["schemas"]["Weekday"];

/**
 * Choose some weekdays.
 *
 * @param props - The choice.
 * @param props.label - What the days are for, the name of the group.
 * @param props.chosen - The days chosen.
 * @param props.onChange - Takes the days chosen after a box is ticked or cleared, Monday first.
 * @returns The boxes.
 */
export function WeekdayChoice({
  label,
  chosen,
  onChange,
}: {
  readonly label: string;
  readonly chosen: readonly Weekday[];
  readonly onChange: (weekdays: readonly Weekday[]) => void;
}) {
  const { formatWeekdays } = useFormat();
  return (
    <fieldset aria-label={label} className="m-0 flex flex-wrap items-center gap-2 border-0 p-0">
      <legend className="float-left mr-1 text-sm">{label}</legend>
      {WEEK.map((day) => (
        <label key={day} className="flex items-center gap-1 text-xs">
          <input
            type="checkbox"
            checked={chosen.includes(day)}
            onChange={(event) => {
              const others = chosen.filter((kept) => kept !== day);
              const after = event.target.checked ? [...others, day] : others;
              onChange(WEEK.filter((ordered) => after.includes(ordered)));
            }}
          />
          {formatWeekdays([day])}
        </label>
      ))}
    </fieldset>
  );
}
