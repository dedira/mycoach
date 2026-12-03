/**
 * Tests of the water-polo sessions of the activities table, against a simulated API
 * answering with the contract's records.
 */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import { apiServer } from "../test/setup";
import { activityPage, listedActivity, listedWaterPolo, waterPoloReport } from "../test/records";
import { UNDO_MS } from "./ActivityRemoval";

/** The badge of the practice, which opens its editor. */
const PRACTICE_BADGE = /^Water-polo practice, .*Correct it$/;

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

/** The removal the API names when a session is removed. */
const REMOVAL = "7d1e2f3a-4b5c-4d6e-8f70-81a2b3c4d5e6";

describe("WaterPolo", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("adds a practice with the duration it starts from, moved by 5 minutes", async () => {
    const sent: unknown[] = [];
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([listedActivity()], { water_polo_minutes: 90 })),
      ),
      http.post("/api/v1/water-polo/sessions", async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({
          fact: waterPoloReport({ duration_minutes: 80 }),
          recorded: true,
        });
      }),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: "Add a water-polo session" }));
    const form = screen.getByRole("form", { name: "Add a water-polo session" });
    const duration = within(form).getByRole("spinbutton", { name: "Duration in minutes" });
    expect(duration).toHaveValue(90);
    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    fireEvent.click(within(form).getByRole("button", { name: /^Effort 6 of 10/ }));
    fireEvent.click(within(form).getByRole("button", { name: "Minus 5 minutes" }));
    fireEvent.click(within(form).getByRole("button", { name: "Minus 5 minutes" }));
    expect(duration).toHaveValue(80);
    expect(sent).toEqual([]);
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    expect(
      await screen.findByText(/^Saved Water-polo practice, .*: 80 min, effort 6\/10\.$/),
    ).toBeVisible();
    expect(sent).toEqual([
      expect.objectContaining({ water_polo_kind: "practice", duration_minutes: 80, effort: 6 }),
    ]);
  });

  it("sends the session of an open form under one identifier, however it is changed", async () => {
    const sent: { session_id: string }[] = [];
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([listedActivity()], { water_polo_minutes: 90 })),
      ),
      http.post("/api/v1/water-polo/sessions", async ({ request }) => {
        sent.push((await request.json()) as { session_id: string });
        return sent.length === 1
          ? HttpResponse.json({ kind: "failed", detail: "lost" }, { status: 503 })
          : HttpResponse.json({ fact: waterPoloReport(), recorded: false });
      }),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: "Add a water-polo session" }));
    const form = screen.getByRole("form", { name: "Add a water-polo session" });
    fireEvent.click(within(form).getByRole("button", { name: /^Effort 6 of 10/ }));
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));
    await waitFor(() => {
      expect(sent).toHaveLength(1);
    });
    fireEvent.click(within(form).getByRole("button", { name: /^Effort 7 of 10/ }));
    fireEvent.click(await within(form).findByRole("button", { name: "Save" }));

    await waitFor(() => {
      expect(sent).toHaveLength(2);
    });
    expect(sent[1]?.session_id).toBe(sent[0]?.session_id);
  });

  it("starts with an empty duration when no session has one", async () => {
    apiServer.use(http.get("/api/v1/activities", () => HttpResponse.json(activityPage())));

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: "Add a water-polo session" }));

    expect(screen.getByRole("spinbutton", { name: "Duration in minutes" })).toHaveValue(null);
  });

  it("lists a reported session among the activities and corrects it from its row", async () => {
    const sent: unknown[] = [];
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([listedActivity()], { water_polo: [listedWaterPolo()] })),
      ),
      http.post("/api/v1/water-polo/corrections", async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({
          fact: waterPoloReport({ duration_minutes: 75, effort: 7, water_polo_kind: null }),
          recorded: true,
        });
      }),
    );

    openDaily();
    const table = await screen.findByRole("table", { name: "Activities" });
    const rows = within(table).getAllByRole("row");
    expect(rows.map((row) => row.textContent)).toEqual([
      expect.stringContaining("Date"),
      expect.stringContaining("Indoor ride"),
      expect.stringContaining("Water-polo practicereported90 min"),
    ]);
    fireEvent.click(within(table).getByRole("button", { name: PRACTICE_BADGE }));
    fireEvent.click(within(table).getByRole("button", { name: "Minus 5 minutes" }));
    fireEvent.click(within(table).getByRole("button", { name: "Minus 5 minutes" }));
    fireEvent.click(within(table).getByRole("button", { name: "Minus 5 minutes" }));
    fireEvent.click(within(table).getByRole("button", { name: /^Effort 7 of 10/ }));
    fireEvent.click(within(table).getByRole("button", { name: "Save" }));

    expect(await screen.findByText(/: 75 min, effort 7\/10\.$/)).toBeVisible();
    expect(sent).toEqual([
      expect.objectContaining({
        session: { session_id: listedWaterPolo().session_id, day: "2026-11-24" },
        duration_minutes: 75,
        effort: 7,
      }),
    ]);
  });

  it("asks before saving a duration over three hours, and saves a changed one at once", async () => {
    const sent: unknown[] = [];
    apiServer.use(
      http.get("/api/v1/activities", () => HttpResponse.json(activityPage())),
      http.post("/api/v1/water-polo/sessions", async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({ fact: waterPoloReport(), recorded: true });
      }),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: "Add a water-polo session" }));
    const form = screen.getByRole("form", { name: "Add a water-polo session" });
    const duration = within(form).getByRole("spinbutton", { name: "Duration in minutes" });
    fireEvent.change(duration, { target: { value: "900" } });
    fireEvent.click(within(form).getByRole("button", { name: /^Effort 6 of 10/ }));
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));
    expect(within(form).getByRole("group", { name: "Confirm the duration" })).toHaveTextContent(
      /^900 min is a long water-polo/,
    );
    expect(sent).toEqual([]);
    expect(within(form).getByRole("group", { name: "Confirm the duration" })).toHaveFocus();
    expect(
      within(form).getByRole("group", { name: "Confirm the duration" }),
    ).toHaveAccessibleDescription(/^900 min is a long water-polo session/);
    expect(within(form).getByRole("button", { name: "Save" })).toBeDisabled();
    fireEvent.change(duration, { target: { value: "90" } });
    expect(within(form).queryByRole("group", { name: "Confirm the duration" })).toBeNull();
    fireEvent.change(duration, { target: { value: "900" } });
    expect(within(form).queryByRole("group", { name: "Confirm the duration" })).toBeNull();
    fireEvent.change(duration, { target: { value: "90" } });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));

    await waitFor(() => {
      expect(sent).toEqual([expect.objectContaining({ duration_minutes: 90, effort: 6 })]);
    });
  });

  it("saves a long correction once the athlete confirms it", async () => {
    const sent: unknown[] = [];
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([], { water_polo: [listedWaterPolo()] })),
      ),
      http.post("/api/v1/water-polo/corrections", async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({
          fact: waterPoloReport({ duration_minutes: 200 }),
          recorded: true,
        });
      }),
    );

    openDaily();
    const table = await screen.findByRole("table", { name: "Activities" });
    fireEvent.click(within(table).getByRole("button", { name: PRACTICE_BADGE }));
    fireEvent.change(within(table).getByRole("spinbutton", { name: "Duration in minutes" }), {
      target: { value: "200" },
    });
    fireEvent.click(within(table).getByRole("button", { name: "Save" }));
    expect(sent).toEqual([]);
    expect(within(table).getByRole("group", { name: "Confirm the duration" })).toHaveFocus();
    expect(within(table).getByRole("button", { name: "Save" })).toBeDisabled();
    const editorDuration = within(table).getByRole("spinbutton", { name: "Duration in minutes" });
    fireEvent.change(editorDuration, { target: { value: "210" } });
    expect(within(table).queryByRole("group", { name: "Confirm the duration" })).toBeNull();
    fireEvent.change(editorDuration, { target: { value: "200" } });
    fireEvent.click(within(table).getByRole("button", { name: "Save" }));
    fireEvent.click(within(table).getByRole("button", { name: "Save anyway" }));

    expect(await screen.findByText(/: 200 min, effort 6\/10\.$/)).toBeVisible();
    expect(sent).toEqual([expect.objectContaining({ duration_minutes: 200 })]);
  });

  it("does not ask again about a long duration a correction keeps", async () => {
    const sent: unknown[] = [];
    const long = listedWaterPolo({ duration_minutes: 200 });
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([], { water_polo: [long] })),
      ),
      http.post("/api/v1/water-polo/corrections", async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({
          fact: waterPoloReport({ duration_minutes: 200, effort: 7 }),
          recorded: true,
        });
      }),
    );

    openDaily();
    const table = await screen.findByRole("table", { name: "Activities" });
    fireEvent.click(within(table).getByRole("button", { name: PRACTICE_BADGE }));
    fireEvent.click(within(table).getByRole("button", { name: /^Effort 7 of 10/ }));
    fireEvent.click(within(table).getByRole("button", { name: "Save" }));

    await waitFor(() => {
      expect(sent).toEqual([expect.objectContaining({ duration_minutes: 200, effort: 7 })]);
    });
  });

  it("removes a session, then brings its reports back on Undo", async () => {
    const asked = { removals: 0, removed: [] as unknown[], restored: [] as unknown[] };
    let isListed = true;
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([], { water_polo: isListed ? [listedWaterPolo()] : [] })),
      ),
      http.post("/api/v1/water-polo/removals", async ({ request }) => {
        asked.removals += 1;
        asked.removed.push(await request.json());
        isListed = false;
        return HttpResponse.json({ removal_id: REMOVAL, facts: [waterPoloReport()] });
      }),
      http.post("/api/v1/water-polo/restores", async ({ request }) => {
        asked.restored.push(await request.json());
        isListed = true;
        return HttpResponse.json({ facts: [waterPoloReport()] });
      }),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Remove Water-polo practice, / }));
    const said = await screen.findByText(/^Removed Water-polo practice, /);
    fireEvent.click(within(said).getByRole("button", { name: /^Undo the removal of / }));

    await waitFor(() => {
      expect(asked.restored).toEqual([{ removal_id: REMOVAL }]);
    });
    expect(await screen.findByRole("button", { name: PRACTICE_BADGE })).toBeVisible();
    expect(asked.removals).toBe(1);
    expect(asked.removed).toEqual([
      expect.objectContaining({
        session: { session_id: listedWaterPolo().session_id, day: listedWaterPolo().day },
      }),
    ]);
  });

  it("lets the removal stand once the time to undo it passed", async () => {
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([], { water_polo: [listedWaterPolo()] })),
      ),
      http.post("/api/v1/water-polo/removals", () =>
        HttpResponse.json({ removal_id: REMOVAL, facts: [waterPoloReport()] }),
      ),
    );
    vi.useFakeTimers({ shouldAdvanceTime: true });

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Remove Water-polo practice, / }));
    await screen.findByText(/^Removed Water-polo practice, /);
    act(() => {
      vi.advanceTimersByTime(UNDO_MS);
    });

    await waitFor(() => {
      expect(screen.queryByText(/^Removed Water-polo practice, /)).toBeNull();
    });
  });

  it("keeps the Undo of each removal for its own time", async () => {
    const match = listedWaterPolo({
      session_id: null,
      water_polo_kind: "match",
      day: "2026-11-26",
    });
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([], { water_polo: [match, listedWaterPolo()] })),
      ),
      http.post("/api/v1/water-polo/removals", () =>
        HttpResponse.json({ removal_id: crypto.randomUUID(), facts: [waterPoloReport()] }),
      ),
    );
    vi.useFakeTimers({ shouldAdvanceTime: true });

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Remove Water-polo practice, / }));
    await screen.findByText(/^Removed Water-polo practice, /);
    act(() => {
      vi.advanceTimersByTime(UNDO_MS / 2);
    });
    fireEvent.click(screen.getByRole("button", { name: /^Remove Water-polo match, / }));
    await screen.findByText(/^Removed Water-polo match, /);
    expect(screen.getByText(/^Removed Water-polo practice, /)).toBeVisible();
    act(() => {
      vi.advanceTimersByTime(UNDO_MS / 2);
    });

    await waitFor(() => {
      expect(screen.queryByText(/^Removed Water-polo practice, /)).toBeNull();
    });
    expect(screen.getByText(/^Removed Water-polo match, /)).toBeVisible();
  });

  it("holds every other write of the table while a water-polo removal is on its way", async () => {
    let answer: (() => void) | undefined;
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([listedActivity()], { water_polo: [listedWaterPolo()] })),
      ),
      http.post(
        "/api/v1/water-polo/removals",
        () =>
          new Promise<Response>((resolve) => {
            answer = () => {
              resolve(HttpResponse.json({ removal_id: REMOVAL, facts: [waterPoloReport()] }));
            };
          }),
      ),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Remove Water-polo practice, / }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /^Indoor ride, .*Rate it$/ })).toBeDisabled();
    });
    expect(screen.getByRole("button", { name: /^Remove Indoor ride, / })).toBeDisabled();
    expect(screen.getByRole("button", { name: PRACTICE_BADGE })).toBeDisabled();
    answer?.();

    expect(await screen.findByText(/^Removed Water-polo practice, /)).toBeVisible();
    expect(screen.getByRole("button", { name: /^Remove Indoor ride, / })).toBeEnabled();
  });

  it("says when another removal had already taken the session", async () => {
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([], { water_polo: [listedWaterPolo()] })),
      ),
      http.post("/api/v1/water-polo/removals", () =>
        HttpResponse.json({ removal_id: REMOVAL, facts: [] }),
      ),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Remove Water-polo practice, / }));

    expect(
      await screen.findByText(/^Water-polo practice, .* was already removed\.$/),
    ).toBeVisible();
    expect(screen.queryByRole("button", { name: /^Undo the removal of / })).toBeNull();
  });

  it("closes an open effort scale once a water-polo correction is saved", async () => {
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([listedActivity()], { water_polo: [listedWaterPolo()] })),
      ),
      http.post("/api/v1/water-polo/corrections", () =>
        HttpResponse.json({ fact: waterPoloReport({ effort: 7 }), recorded: true }),
      ),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Indoor ride, .*Rate it$/ }));
    fireEvent.click(screen.getByRole("button", { name: PRACTICE_BADGE }));
    expect(screen.getAllByText("How hard did it feel, from 1 to 10?")).toHaveLength(2);
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText(/: 90 min, effort 7\/10\.$/)).toBeVisible();
    expect(screen.queryByText("How hard did it feel, from 1 to 10?")).toBeNull();
    expect(screen.getByRole("button", { name: /^Indoor ride, .*Rate it$/ })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
  });

  it("says a session saved for a day of another page is listed there", async () => {
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([listedActivity()], { water_polo_minutes: 90 })),
      ),
      http.post("/api/v1/water-polo/sessions", () =>
        HttpResponse.json({ fact: waterPoloReport(), recorded: true }),
      ),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: "Add a water-polo session" }));
    fireEvent.click(screen.getByRole("button", { name: /^Effort 6 of 10/ }));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("It is listed on another page of the table.")).toBeVisible();
  });

  it("says nothing of another page once the page read again lists the session", async () => {
    let added: string | null = null;
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(
          activityPage([listedActivity()], {
            water_polo_minutes: 90,
            water_polo: added === null ? [] : [listedWaterPolo({ session_id: added })],
          }),
        ),
      ),
      http.post("/api/v1/water-polo/sessions", async ({ request }) => {
        added = ((await request.json()) as { session_id: string }).session_id;
        return HttpResponse.json({ fact: waterPoloReport(), recorded: true });
      }),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: "Add a water-polo session" }));
    fireEvent.click(screen.getByRole("button", { name: /^Effort 6 of 10/ }));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByRole("button", { name: PRACTICE_BADGE })).toBeVisible();
    expect(screen.getByText(/^Saved Water-polo practice, /)).toBeVisible();
    expect(screen.queryByText("It is listed on another page of the table.")).toBeNull();
  });

  it("holds the water-polo writes while an effort tap is on its way", async () => {
    let answer: (() => void) | undefined;
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([listedActivity()], { water_polo: [listedWaterPolo()] })),
      ),
      http.post(
        "/api/v1/efforts",
        () =>
          new Promise<Response>((resolve) => {
            answer = () => {
              resolve(HttpResponse.json({ kind: "failed", detail: "lost" }, { status: 503 }));
            };
          }),
      ),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Indoor ride, .*Rate it$/ }));
    fireEvent.click(screen.getByRole("button", { name: /^Effort 5 of 10/ }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: PRACTICE_BADGE })).toBeDisabled();
    });
    expect(screen.getByRole("button", { name: /^Remove Water-polo practice, / })).toBeDisabled();
    answer?.();

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /^Remove Water-polo practice, / })).toBeEnabled();
    });
  });

  it("holds the removal of a row while a water-polo session is being added", async () => {
    let answer: (() => void) | undefined;
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([listedActivity()], { water_polo_minutes: 90 })),
      ),
      http.post(
        "/api/v1/water-polo/sessions",
        () =>
          new Promise<Response>((resolve) => {
            answer = () => {
              resolve(HttpResponse.json({ fact: waterPoloReport(), recorded: true }));
            };
          }),
      ),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: "Add a water-polo session" }));
    fireEvent.click(screen.getByRole("button", { name: /^Effort 6 of 10/ }));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /^Remove Indoor ride, / })).toBeDisabled();
    });
    expect(screen.getByRole("button", { name: /^Indoor ride, .*Rate it$/ })).toBeDisabled();
    answer?.();

    expect(await screen.findByText(/^Saved Water-polo practice, /)).toBeVisible();
    expect(screen.getByRole("button", { name: /^Remove Indoor ride, / })).toBeEnabled();
  });
});
