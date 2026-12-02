/**
 * Tests of the daily view against a simulated API answering with the contract's
 * records: the week, today's brief, the activities and their efforts, the memory and
 * the recent facts.
 */
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, onTestFinished, vi } from "vitest";

import { App } from "../App";
import type { components } from "../api/schema";
import type { Problem } from "../api/errors";
import { apiServer } from "../test/setup";
import { showTab } from "../test/tabs";
import {
  activityPage,
  dueToday,
  listedActivity,
  memoryView,
  plannedSession,
  plannedWeek,
  ratedEffort,
  recordedFacts,
} from "../test/records";

type FactRemoval = components["schemas"]["FactRemoval"];

/** The answer when the week was never planned again. */
const NEVER_REPLANNED = { kind: "not_found", detail: "No week replan job was asked for yet." };

/** The memory's tab, named with the count of changes waiting. */
const MEMORY_TAB = /^Memory/;

/** A start the app cannot read, on a day not of the calendar. */
const UNREADABLE_START = "2026-02-30T08:00:00";

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

/**
 * Answer a message sent to the coach as processed at once.
 *
 * @returns The handlers of the message and of its job.
 */
function processedMessage() {
  return [
    http.post("/api/v1/messages", () =>
      HttpResponse.json(
        {
          job_id: "m-1",
          status: "queued",
          asked_at: "2026-11-26T08:00:00+01:00",
          finished_at: null,
          failure: null,
          result: null,
        },
        { status: 202 },
      ),
    ),
    http.get("/api/v1/messages/m-1", () =>
      HttpResponse.json({
        job_id: "m-1",
        status: "succeeded",
        asked_at: "2026-11-26T08:00:00+01:00",
        finished_at: "2026-11-26T08:00:05+01:00",
        failure: null,
        result: {
          message: {
            message_id: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
            received_at: "2026-11-26T08:00:00+01:00",
            text: "Rest on Mondays",
          },
          outcome: "understood",
          facts: [],
          memory_updates: [],
          proposals: [],
          proposals_failed: false,
        },
      }),
    ),
  ];
}

/**
 * Send a message to the coach from the chat.
 *
 * @param text - What the athlete writes.
 */
function sendMessage(text: string): void {
  fireEvent.change(screen.getByLabelText("Message to the coach"), { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
}

describe("DailyScreen", () => {
  it("shows each planned session of the week with the band of its zone, as the API gives it", async () => {
    apiServer.use(
      http.get("/api/v1/weeks/:week", () =>
        HttpResponse.json(
          plannedWeek([
            plannedSession({
              day: "2026-11-24",
              title: "Hill repeats",
              zone: 4,
              duration_minutes: 70,
            }),
            plannedSession({ day: "2026-11-29", title: "Long run", zone: 3, duration_minutes: 90 }),
          ]),
        ),
      ),
    );

    openDaily();

    const week = await screen.findByRole("heading", { name: "This week, from Monday 23 November" });
    const strip = week.closest("section");
    if (strip === null) {
      throw new Error("The week has no section");
    }
    expect(await within(strip).findByText("Hill repeats")).toBeInTheDocument();
    expect(within(strip).getByText("High · zone 4")).toBeInTheDocument();
    expect(within(strip).getByText("Moderate · zone 3")).toBeInTheDocument();
    expect(within(strip).getAllByText("Rest")).toHaveLength(5);
    expect(within(strip).getByText("Passes every rule")).toBeInTheDocument();
  });

  it("states the goal of the week: its energy system, general or for one sport, and why", async () => {
    apiServer.use(
      http.get("/api/v1/weeks/:week", () =>
        HttpResponse.json(
          plannedWeek([plannedSession()], {
            energy_system: "anaerobic_lactic",
            sport: "trail_running",
            summary: "Build the lactic capacity the trail's climbs ask for.",
          }),
        ),
      ),
    );

    openDaily();

    const goal = await screen.findByRole("group", { name: "Goal of the week" });
    expect(within(goal).getByText("Anaerobic lactic")).toBeInTheDocument();
    expect(within(goal).getByText("Trail running only")).toBeInTheDocument();
    expect(
      within(goal).getByText("Build the lactic capacity the trail's climbs ask for."),
    ).toBeInTheDocument();
  });

  it("calls a week that works its energy system across sports general", async () => {
    apiServer.use(
      http.get("/api/v1/weeks/:week", () => HttpResponse.json(plannedWeek([plannedSession()]))),
    );

    openDaily();

    const goal = await screen.findByRole("group", { name: "Goal of the week" });
    expect(within(goal).getByText("Aerobic")).toBeInTheDocument();
    expect(within(goal).getByText("General")).toBeInTheDocument();
  });

  it("says a week planned before goals existed has none", async () => {
    apiServer.use(
      http.get("/api/v1/weeks/:week", () =>
        HttpResponse.json(plannedWeek([plannedSession()], null)),
      ),
    );

    openDaily();

    expect(await screen.findByText(/No goal for this week/)).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Goal of the week" })).toBeNull();
  });

  it("briefs each session from today on in its day of the week, not the past ones", async () => {
    vi.useFakeTimers({ toFake: ["Date"], now: new Date("2026-11-26T08:00:00") });
    onTestFinished(() => {
      vi.useRealTimers();
    });
    apiServer.use(
      http.get("/api/v1/weeks/:week", () =>
        HttpResponse.json(
          plannedWeek([
            plannedSession({ day: "2026-11-24", title: "Hill repeats", description: "Hills." }),
            plannedSession({ day: "2026-11-26", title: "Easy run", zone: 2, distance_km: 8 }),
          ]),
        ),
      ),
    );

    openDaily();

    expect(await screen.findByText("Flat route, conversation pace.")).toBeInTheDocument();
    expect(screen.getByText("Hill repeats")).toBeInTheDocument();
    expect(screen.queryByText("Hills.")).toBeNull();
    expect(screen.getByText("50 min · 8.0 km")).toBeInTheDocument();
    expect(screen.getAllByText("Easy · zone 2").length).toBeGreaterThan(0);
  });

  it("opens the chat on the coach's debrief question and its example answer", async () => {
    apiServer.use(
      http.get("/api/v1/today", () =>
        HttpResponse.json(
          dueToday({
            ask: {
              question: "How hard did each one feel, from 1 to 10? Answer in one message",
              example_answer: "RPE 5 pour le vélo d'hier",
            },
          }),
        ),
      ),
    );

    openDaily();

    const question = await screen.findByRole("article", { name: "Coach's question" });
    expect(question).toHaveTextContent("How hard did each one feel, from 1 to 10?");
    expect(within(question).getByText("RPE 5 pour le vélo d'hier")).toBeInTheDocument();
  });

  it("asks nothing in the chat when no activity waits for its effort", async () => {
    let isTodayRead = false;
    apiServer.use(
      http.get("/api/v1/today", () => {
        isTodayRead = true;
        return HttpResponse.json(dueToday());
      }),
    );

    openDaily();

    await waitFor(() => {
      expect(isTodayRead).toBe(true);
    });
    await screen.findByLabelText("Message to the coach");
    expect(screen.queryByRole("article", { name: "Coach's question" })).toBeNull();
  });

  it("shows the coach's question as text, never as markup", async () => {
    apiServer.use(
      http.get("/api/v1/today", () =>
        HttpResponse.json(
          dueToday({
            ask: { question: "<b>How hard</b>", example_answer: "<i>RPE 5</i>" },
          }),
        ),
      ),
    );

    openDaily();

    const question = await screen.findByRole("article", { name: "Coach's question" });
    expect(question).toHaveTextContent("<b>How hard</b>.");
    expect(within(question).getByText("<i>RPE 5</i>")).toBeInTheDocument();
    expect(question.querySelector("b, i")).toBeNull();
  });

  it("reads the debrief question and the latest replanning again once an effort is tapped", async () => {
    let todayReads = 0;
    let replanReads = 0;
    apiServer.use(
      http.get("/api/v1/today", () => {
        todayReads += 1;
        return HttpResponse.json(dueToday());
      }),
      http.get("/api/v1/week-replans/latest", () => {
        replanReads += 1;
        return HttpResponse.json(NEVER_REPLANNED, { status: 404 });
      }),
      http.get("/api/v1/activities", () => HttpResponse.json(activityPage([listedActivity()]))),
      http.post("/api/v1/efforts", () => HttpResponse.json(ratedEffort(5))),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Indoor ride/ }));
    await waitFor(() => {
      expect(todayReads).toBeGreaterThan(0);
      expect(replanReads).toBeGreaterThan(0);
    });
    const readsBefore = todayReads;
    const replanReadsBefore = replanReads;
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));

    await waitFor(() => {
      expect(todayReads).toBeGreaterThan(readsBefore);
      expect(replanReads).toBeGreaterThan(replanReadsBefore);
    });
  });

  it("lists the activities with their effort, and rates one in one tap through the API", async () => {
    let activityReads = 0;
    let sent: unknown;
    apiServer.use(
      http.get("/api/v1/activities", () => {
        activityReads += 1;
        return HttpResponse.json(activityPage([listedActivity()]));
      }),
      http.post("/api/v1/efforts", async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(ratedEffort(5));
      }),
    );

    openDaily();

    const badge = await screen.findByRole("button", {
      name: /^Indoor ride, .*: effort unknown\. Rate it/,
    });
    expect(badge).toHaveTextContent("Unknown");
    expect(screen.queryByRole("button", { name: "Effort 5 of 10, Moderate" })).toBeNull();
    fireEvent.click(badge);
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));

    expect(await screen.findByText(/Saved for Indoor ride, .*: 5\/10/)).toBeInTheDocument();
    expect(sent).toMatchObject({ activity_id: "1", effort: 5 });
    await waitFor(() => {
      expect(activityReads).toBeGreaterThan(1);
    });
  });

  it("shows an estimated effort with its band and source, and corrects it in one tap", async () => {
    let sent: unknown;
    const estimated = listedActivity({
      effort: 5,
      effort_source: "heart_rate",
      lowest_effort: 4,
      highest_effort: 6,
    });
    apiServer.use(
      http.get("/api/v1/activities", () => HttpResponse.json(activityPage([estimated]))),
      http.post("/api/v1/efforts", async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(ratedEffort(7));
      }),
    );

    openDaily();

    const badge = await screen.findByRole("button", {
      name: /Moderate 5 of 10, estimated from heart rate, counts\. Change it/,
    });
    expect(badge).toHaveTextContent("Moderate 5");
    fireEvent.click(badge);
    expect(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    fireEvent.click(screen.getByRole("button", { name: "Effort 7 of 10, High" }));

    expect(await screen.findByText(/Saved for Indoor ride, .*: 7\/10/)).toBeInTheDocument();
    expect(sent).toMatchObject({ activity_id: "1", effort: 7 });
  });

  it("shows the effort of an activity no rating can reach, without a way to rate it", async () => {
    const unreachable = listedActivity({
      effort: 5,
      effort_source: "power",
      lowest_effort: 4,
      highest_effort: 6,
      rateable: false,
    });
    apiServer.use(
      http.get("/api/v1/activities", () => HttpResponse.json(activityPage([unreachable]))),
    );

    openDaily();

    expect(await screen.findByText("Moderate 5")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Indoor ride/ })).toBeNull();
  });

  it("reads the activities again when a tap finds the activity out of reach", async () => {
    const gone: Problem = { kind: "not_found", detail: "No recorded activity a rating can reach." };
    let activityReads = 0;
    apiServer.use(
      http.get("/api/v1/activities", () => {
        activityReads += 1;
        return HttpResponse.json(activityPage([listedActivity()]));
      }),
      http.post("/api/v1/efforts", () => HttpResponse.json(gone, { status: 404 })),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Indoor ride/ }));
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));

    expect(await screen.findByText(gone.detail)).toBeInTheDocument();
    await waitFor(() => {
      expect(activityReads).toBeGreaterThan(1);
    });
  });

  it("draws a new tap after a refused one, even for the same effort", async () => {
    const removed: Problem = { kind: "conflict", detail: "The effort of this tap was removed." };
    const tapIds: string[] = [];
    apiServer.use(
      http.get("/api/v1/activities", () => HttpResponse.json(activityPage([listedActivity()]))),
      http.post("/api/v1/efforts", async ({ request }) => {
        const body = (await request.json()) as { tap_id: string };
        tapIds.push(body.tap_id);
        const isFirst = tapIds.length === 1;
        return isFirst
          ? HttpResponse.json(removed, { status: 409 })
          : HttpResponse.json(ratedEffort(5));
      }),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Indoor ride/ }));
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));
    expect(await screen.findByText(removed.detail)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    fireEvent.click(await screen.findByRole("button", { name: "Effort 5 of 10, Moderate" }));

    expect(await screen.findByText(/Saved for Indoor ride, .*: 5\/10/)).toBeInTheDocument();
    expect(tapIds).toHaveLength(2);
    expect(tapIds[1]).not.toBe(tapIds[0]);
  });

  it("sends the same tap again under the same identifier after a failed send", async () => {
    const busy: Problem = { kind: "busy", detail: "Another write held the lock too long." };
    const tapIds: string[] = [];
    apiServer.use(
      http.get("/api/v1/activities", () => HttpResponse.json(activityPage([listedActivity()]))),
      http.post("/api/v1/efforts", async ({ request }) => {
        const body = (await request.json()) as { tap_id: string };
        tapIds.push(body.tap_id);
        const isFirst = tapIds.length === 1;
        return isFirst
          ? HttpResponse.json(busy, { status: 503 })
          : HttpResponse.json(ratedEffort(5));
      }),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Indoor ride/ }));
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));
    expect(await screen.findByText(busy.detail)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));

    expect(await screen.findByText(/Saved for Indoor ride, .*: 5\/10/)).toBeInTheDocument();
    expect(tapIds).toHaveLength(2);
    expect(tapIds[1]).toBe(tapIds[0]);
  });

  it("sends the same tap again under the same identifier after its scale was closed and opened", async () => {
    const busy: Problem = { kind: "busy", detail: "Another write held the lock too long." };
    const tapIds: string[] = [];
    apiServer.use(
      http.get("/api/v1/activities", () => HttpResponse.json(activityPage([listedActivity()]))),
      http.post("/api/v1/efforts", async ({ request }) => {
        const body = (await request.json()) as { tap_id: string };
        tapIds.push(body.tap_id);
        const isFirst = tapIds.length === 1;
        return isFirst
          ? HttpResponse.json(busy, { status: 503 })
          : HttpResponse.json(ratedEffort(5));
      }),
    );

    openDaily();
    const badge = await screen.findByRole("button", { name: /^Indoor ride/ });
    fireEvent.click(badge);
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));
    expect(await screen.findByText(busy.detail)).toBeInTheDocument();
    fireEvent.click(badge);
    expect(screen.queryByRole("button", { name: "Effort 5 of 10, Moderate" })).toBeNull();
    fireEvent.click(badge);
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));

    expect(await screen.findByText(/Saved for Indoor ride, .*: 5\/10/)).toBeInTheDocument();
    expect(tapIds).toHaveLength(2);
    expect(tapIds[1]).toBe(tapIds[0]);
  });

  it("forgets a tap left unanswered once a tap of its activity is saved", async () => {
    const busy: Problem = { kind: "busy", detail: "Another write held the lock too long." };
    const tapIds: string[] = [];
    apiServer.use(
      http.get("/api/v1/activities", () => HttpResponse.json(activityPage([listedActivity()]))),
      http.post("/api/v1/efforts", async ({ request }) => {
        const body = (await request.json()) as { tap_id: string };
        tapIds.push(body.tap_id);
        const isFirst = tapIds.length === 1;
        return isFirst
          ? HttpResponse.json(busy, { status: 503 })
          : HttpResponse.json(ratedEffort(5));
      }),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Indoor ride/ }));
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));
    expect(await screen.findByText(busy.detail)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));
    expect(await screen.findByText(/Saved for Indoor ride, .*: 5\/10/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^Indoor ride/ }));
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));

    await waitFor(() => {
      expect(tapIds).toHaveLength(3);
    });
    expect(tapIds[1]).toBe(tapIds[0]);
    expect(tapIds[2]).not.toBe(tapIds[0]);
  });

  it("sends an unanswered tap again under its identifier after a page turned", async () => {
    const busy: Problem = { kind: "busy", detail: "Another write held the lock too long." };
    const tapIds: string[] = [];
    apiServer.use(
      http.get("/api/v1/activities", ({ request }) => {
        const isSecond = new URL(request.url).searchParams.get("page") === "2";
        const shown = isSecond
          ? listedActivity({ activity_id: "2", name: "Older run" })
          : listedActivity();
        return HttpResponse.json(
          activityPage([shown], { page: isSecond ? 2 : 1, page_count: 2, total: 21 }),
        );
      }),
      http.post("/api/v1/efforts", async ({ request }) => {
        const body = (await request.json()) as { tap_id: string };
        tapIds.push(body.tap_id);
        const isFirst = tapIds.length === 1;
        return isFirst
          ? HttpResponse.json(busy, { status: 503 })
          : HttpResponse.json(ratedEffort(5));
      }),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Indoor ride/ }));
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));
    expect(await screen.findByText(busy.detail)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    await screen.findByText("Older run");
    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    fireEvent.click(await screen.findByRole("button", { name: /^Indoor ride/ }));
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));

    expect(await screen.findByText(/Saved for Indoor ride, .*: 5\/10/)).toBeInTheDocument();
    expect(tapIds).toHaveLength(2);
    expect(tapIds[1]).toBe(tapIds[0]);
  });

  it("draws a new tap once its activity was rated otherwise since the unanswered one", async () => {
    const busy: Problem = { kind: "busy", detail: "Another write held the lock too long." };
    const tapIds: string[] = [];
    let isRatedInChat = false;
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(
          activityPage([
            isRatedInChat
              ? listedActivity({ effort: 7, effort_source: "level" })
              : listedActivity(),
          ]),
        ),
      ),
      http.post("/api/v1/efforts", async ({ request }) => {
        const body = (await request.json()) as { tap_id: string };
        tapIds.push(body.tap_id);
        const isFirst = tapIds.length === 1;
        return isFirst
          ? HttpResponse.json(busy, { status: 503 })
          : HttpResponse.json(ratedEffort(5));
      }),
      ...processedMessage(),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Indoor ride/ }));
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));
    expect(await screen.findByText(busy.detail)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^Indoor ride/ }));
    isRatedInChat = true;
    sendMessage("RPE 7 for the ride");
    const badge = await screen.findByRole("button", { name: /^Indoor ride, .*7 of 10/ });
    fireEvent.click(badge);
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));

    await waitFor(() => {
      expect(tapIds).toHaveLength(2);
    });
    expect(tapIds[1]).not.toBe(tapIds[0]);
  });

  it("sends an unanswered tap again once its activity is listed with the effort it sent", async () => {
    const busy: Problem = { kind: "busy", detail: "Another write held the lock too long." };
    const tapIds: string[] = [];
    let isListedAgain = false;
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(
          activityPage([
            isListedAgain
              ? listedActivity({ effort: 5, effort_source: "rated" })
              : listedActivity(),
          ]),
        ),
      ),
      http.post("/api/v1/efforts", async ({ request }) => {
        const body = (await request.json()) as { tap_id: string };
        tapIds.push(body.tap_id);
        const isFirst = tapIds.length === 1;
        return isFirst
          ? HttpResponse.json(busy, { status: 503 })
          : HttpResponse.json(ratedEffort(5));
      }),
      ...processedMessage(),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: /^Indoor ride/ }));
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));
    expect(await screen.findByText(busy.detail)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^Indoor ride/ }));
    isListedAgain = true;
    sendMessage("Slept well");
    const badge = await screen.findByRole("button", { name: /^Indoor ride, .*5 of 10/ });
    fireEvent.click(badge);
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, Moderate" }));

    await waitFor(() => {
      expect(tapIds).toHaveLength(2);
    });
    expect(tapIds[1]).toBe(tapIds[0]);
  });

  it("pages through the activities, the newest first", async () => {
    const pages: (string | null)[] = [];
    apiServer.use(
      http.get("/api/v1/activities", ({ request }) => {
        const page = new URL(request.url).searchParams.get("page");
        pages.push(page);
        const isSecond = page === "2";
        return HttpResponse.json(
          activityPage([listedActivity(isSecond ? { activity_id: "2", name: "Older run" } : {})], {
            page: isSecond ? 2 : 1,
            page_count: 2,
            total: 21,
          }),
        );
      }),
    );

    openDaily();
    expect(await screen.findByText("Page 1 of 2")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    expect(await screen.findByText("Older run")).toBeInTheDocument();
    expect(screen.getByText("Page 2 of 2")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
    expect(pages).toEqual(["1", "2"]);
  });

  it("accepts a proposal through the API and reads the memory again", async () => {
    let memoryReads = 0;
    let accepted: string | undefined;
    const proposal = {
      proposal_id: "p-1",
      message_id: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
      proposed_at: "2026-11-26T08:00:00+01:00",
      description: "Monday is a rest day",
      update: {
        kind: "preference" as const,
        long_run_weekdays: null,
        rest_weekdays: ["monday" as const],
      },
    };
    apiServer.use(
      http.get("/api/v1/memory", () => {
        memoryReads += 1;
        const isFirst = memoryReads === 1;
        return HttpResponse.json(memoryView({ pending: isFirst ? [proposal] : [] }));
      }),
      http.post("/api/v1/memory/proposals/:id/accept", ({ params }) => {
        accepted = String(params.id);
        return HttpResponse.json(proposal);
      }),
    );

    openDaily();
    await showTab(MEMORY_TAB);
    fireEvent.click(await screen.findByRole("button", { name: "Remember it" }));

    expect(await screen.findByText("Nothing waits for you.")).toBeInTheDocument();
    expect(accepted).toBe("p-1");
  });

  it("removes a recorded fact as listed, through the API", async () => {
    const sent: FactRemoval[] = [];
    const fact = {
      kind: "check_in" as const,
      message_id: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
      day: "2026-11-26",
      sleep_quality: "poor" as const,
      heavy_legs: null,
    };
    apiServer.use(
      http.get("/api/v1/facts", () =>
        HttpResponse.json(
          recordedFacts([{ reference: "8f14e45f/1", position: 1, index: 0, fact }]),
        ),
      ),
      http.post("/api/v1/facts/removals", async ({ request }) => {
        sent.push((await request.json()) as FactRemoval);
        return HttpResponse.json({ facts: [fact] });
      }),
    );

    openDaily();
    await showTab("Recorded");
    fireEvent.click(await screen.findByRole("button", { name: /Remove: check-in/ }));

    await waitFor(() => {
      expect(sent).toEqual([{ facts: [{ index: 0, fact }] }]);
    });
  });

  it("keeps the other parts working when one cannot show its data", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([listedActivity({ start_local: UNREADABLE_START })])),
      ),
    );

    openDaily();

    expect(await screen.findByText(/cannot read: 2026-02-30/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Fetch activities" })).toBeEnabled();
    expect(screen.getByLabelText("Message to the coach")).toBeInTheDocument();
    expect(screen.getByText("Waiting for you")).toBeInTheDocument();
    spy.mockRestore();
  });

  it("reads a failed part afresh when the Today link is followed", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(activityPage([listedActivity({ start_local: UNREADABLE_START })])),
      ),
    );
    openDaily();
    await screen.findByText(/cannot read: 2026-02-30/);
    apiServer.use(
      http.get("/api/v1/activities", () => HttpResponse.json(activityPage([listedActivity()]))),
    );

    fireEvent.click(screen.getByRole("link", { name: "Today" }));

    expect(await screen.findByText(/Thursday 26 November/)).toBeInTheDocument();
    spy.mockRestore();
  });

  it("says when the week the coach proposed was not stored", async () => {
    apiServer.use(
      http.post("/api/v1/week-proposals", () =>
        HttpResponse.json(
          {
            job_id: "w-2",
            status: "queued",
            asked_at: "2026-11-26T08:00:00+01:00",
            finished_at: null,
            failure: null,
            result: null,
          },
          { status: 202 },
        ),
      ),
      http.get("/api/v1/week-proposals/w-2", () =>
        HttpResponse.json({
          job_id: "w-2",
          status: "succeeded",
          asked_at: "2026-11-26T08:00:00+01:00",
          finished_at: "2026-11-26T08:01:00+01:00",
          failure: null,
          result: {
            proposal: {
              plan: null,
              report: { violations: [], notices: [] },
              attempts: [],
              usages: [],
            },
            checked: null,
            changed_inputs: [],
            refused: { violations: [], notices: [] },
          },
        }),
      ),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: "Plan next week" }));

    expect(await screen.findByText(/nothing was stored/)).toBeInTheDocument();
    expect(screen.queryByText("Next week is planned.")).toBeNull();
  });

  it("shows text from the model as text, never as markup", async () => {
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(
          activityPage([listedActivity({ name: "<img src=x onerror=alert(1)><b>Ride</b>" })]),
        ),
      ),
    );

    openDaily();

    expect(await screen.findByText("<img src=x onerror=alert(1)><b>Ride</b>")).toBeInTheDocument();
    expect(document.querySelector("img")).toBeNull();
    expect(document.querySelector("b")).toBeNull();
  });

  it("reads the memory, the debrief and the latest replanning again once a message is processed", async () => {
    let memoryReads = 0;
    let todayReads = 0;
    let replanReads = 0;
    apiServer.use(
      http.get("/api/v1/week-replans/latest", () => {
        replanReads += 1;
        return HttpResponse.json(NEVER_REPLANNED, { status: 404 });
      }),
      http.get("/api/v1/memory", () => {
        memoryReads += 1;
        return HttpResponse.json(memoryView());
      }),
      http.get("/api/v1/today", () => {
        todayReads += 1;
        return HttpResponse.json(dueToday());
      }),
      ...processedMessage(),
    );

    openDaily();
    await screen.findByText("Waiting for you");
    await waitFor(() => {
      expect(todayReads).toBeGreaterThan(0);
      expect(replanReads).toBeGreaterThan(0);
    });
    const readsBefore = memoryReads;
    const todayReadsBefore = todayReads;
    const replanReadsBefore = replanReads;
    sendMessage("Rest on Mondays");

    await waitFor(() => {
      expect(memoryReads).toBeGreaterThan(readsBefore);
      expect(todayReads).toBeGreaterThan(todayReadsBefore);
      expect(replanReads).toBeGreaterThan(replanReadsBefore);
    });
  });

  it("asks the coach for next week and says once it is planned", async () => {
    const spy = vi.fn();
    apiServer.use(
      http.post("/api/v1/week-proposals", () => {
        spy();
        return HttpResponse.json(
          {
            job_id: "w-1",
            status: "queued",
            asked_at: "2026-11-26T08:00:00+01:00",
            finished_at: null,
            failure: null,
            result: null,
          },
          { status: 202 },
        );
      }),
      http.get("/api/v1/week-proposals/w-1", () =>
        HttpResponse.json({
          job_id: "w-1",
          status: "succeeded",
          asked_at: "2026-11-26T08:00:00+01:00",
          finished_at: "2026-11-26T08:01:00+01:00",
          failure: null,
          result: {
            proposal: {
              plan: null,
              report: { violations: [], notices: [] },
              attempts: [],
              usages: [],
            },
            checked: plannedWeek([plannedSession()]).checked,
            changed_inputs: [],
            refused: null,
          },
        }),
      ),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: "Plan next week" }));

    expect(await screen.findByText("Next week is planned.")).toBeInTheDocument();
    expect(spy).toHaveBeenCalledOnce();
  });

  it("still reads the other parts again once a message is processed after one part failed", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    let memoryReads = 0;
    apiServer.use(
      http.get("/api/v1/activities", async () => {
        await screen.findByText("Nothing waits for you.");
        return HttpResponse.json(activityPage([listedActivity({ start_local: UNREADABLE_START })]));
      }),
      http.get("/api/v1/memory", () => {
        memoryReads += 1;
        return HttpResponse.json(memoryView());
      }),
      ...processedMessage(),
    );

    openDaily();
    await screen.findByText(/cannot read: 2026-02-30/);
    const readsBefore = memoryReads;
    sendMessage("Rest on Mondays");

    await waitFor(() => {
      expect(memoryReads).toBeGreaterThan(readsBefore);
    });
    spy.mockRestore();
  });

  it("signs a memory that could not be read on its tab, and moves between tabs by keyboard", async () => {
    apiServer.use(
      http.get("/api/v1/memory", () =>
        HttpResponse.json({ kind: "internal", detail: "The server failed." } satisfies Problem, {
          status: 500,
        }),
      ),
    );

    openDaily();

    const memoryTab = await screen.findByRole("tab", { name: "Memory · ?" });
    const chatTab = screen.getByRole("tab", { name: "Chat" });
    fireEvent.keyDown(chatTab, { key: "ArrowRight" });
    expect(memoryTab).toHaveAttribute("aria-selected", "true");
    expect(memoryTab).toHaveFocus();
    fireEvent.keyDown(memoryTab, { key: "End" });
    expect(screen.getByRole("tab", { name: "Recorded" })).toHaveAttribute("aria-selected", "true");
  });

  it("reads the memory again when a decision is refused, so a proposal decided elsewhere goes", async () => {
    let memoryReads = 0;
    const proposal = {
      proposal_id: "p-2",
      message_id: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
      proposed_at: "2026-11-26T08:00:00+01:00",
      description: "Monday is a rest day",
      update: {
        kind: "preference" as const,
        long_run_weekdays: null,
        rest_weekdays: ["monday" as const],
      },
    };
    apiServer.use(
      http.get("/api/v1/memory", () => {
        memoryReads += 1;
        const isFirst = memoryReads === 1;
        return HttpResponse.json(memoryView({ pending: isFirst ? [proposal] : [] }));
      }),
      http.post("/api/v1/memory/proposals/:id/reject", () =>
        HttpResponse.json(
          { kind: "conflict", detail: "This proposal was already decided." } satisfies Problem,
          { status: 409 },
        ),
      ),
    );

    openDaily();
    await showTab(MEMORY_TAB);
    fireEvent.click(await screen.findByRole("button", { name: "Not now" }));

    expect(await screen.findByText("Nothing waits for you.")).toBeInTheDocument();
  });

  it("reads the week and the debrief again once a fact is removed, since they read the facts", async () => {
    let weekReads = 0;
    let todayReads = 0;
    const fact = {
      kind: "check_in" as const,
      message_id: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
      day: "2026-11-26",
      sleep_quality: "poor" as const,
      heavy_legs: null,
    };
    apiServer.use(
      http.get("/api/v1/weeks/:week", () => {
        weekReads += 1;
        return HttpResponse.json(plannedWeek());
      }),
      http.get("/api/v1/facts", () =>
        HttpResponse.json(
          recordedFacts([{ reference: "8f14e45f/1", position: 1, index: 0, fact }]),
        ),
      ),
      http.post("/api/v1/facts/removals", () => HttpResponse.json({ facts: [fact] })),
      http.get("/api/v1/today", () => {
        todayReads += 1;
        return HttpResponse.json(dueToday());
      }),
    );

    openDaily();
    await showTab("Recorded");
    const button = await screen.findByRole("button", { name: /Remove: check-in/ });
    await waitFor(() => {
      expect(todayReads).toBeGreaterThan(0);
    });
    const readsBefore = weekReads;
    const todayReadsBefore = todayReads;
    fireEvent.click(button);

    await waitFor(() => {
      expect(weekReads).toBeGreaterThan(readsBefore);
      expect(todayReads).toBeGreaterThan(todayReadsBefore);
    });
  });

  it("keeps Plan next week disabled while the proposal cannot be read for a passing reason", async () => {
    apiServer.use(
      http.post("/api/v1/week-proposals", () =>
        HttpResponse.json(
          {
            job_id: "w-3",
            status: "queued",
            asked_at: "2026-11-26T08:00:00+01:00",
            finished_at: null,
            failure: null,
            result: null,
          },
          { status: 202 },
        ),
      ),
      http.get("/api/v1/week-proposals/w-3", () =>
        HttpResponse.json({ kind: "busy", detail: "Busy." } satisfies Problem, { status: 503 }),
      ),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: "Plan next week" }));

    expect(await screen.findByText("The coach is planning next week.")).toBeInTheDocument();
    expect(screen.queryByText(/Busy/)).toBeNull();
    expect(screen.getByRole("button", { name: "Plan next week" })).toBeDisabled();
  });

  it("shows the heart rate effort beside a power effort that counts, which alone is outlined", async () => {
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(
          activityPage([
            listedActivity({
              effort: 10,
              effort_source: "power",
              lowest_effort: 9,
              highest_effort: 10,
              heart_rate_effort: { band: "moderate", effort: 5, lowest: 4, highest: 6 },
            }),
          ]),
        ),
      ),
    );

    openDaily();

    const counted = await screen.findByRole("button", {
      name: /^Indoor ride, .*: Maximal 10 of 10, estimated from power, counts\. Change it/,
    });
    const heartRate = screen.getByTitle("Heart rate: Moderate 5 of 10, does not count");
    const countedBadge = within(counted).getByText("Maximal 10");
    expect(countedBadge).toHaveClass("bg-maximal-tint", "ring-maximal-solid");
    expect(heartRate).toHaveClass("bg-moderate-tint");
    expect(heartRate.className).not.toMatch(/ring-/);
    expect(heartRate).toHaveTextContent("Heart rate, does not count:");
  });

  it("shows a single badge when the heart rate effort is the one that counts", async () => {
    apiServer.use(
      http.get("/api/v1/activities", () =>
        HttpResponse.json(
          activityPage([
            listedActivity({
              effort: 5,
              effort_source: "heart_rate",
              lowest_effort: 4,
              highest_effort: 6,
              heart_rate_effort: { band: "moderate", effort: 5, lowest: 4, highest: 6 },
            }),
          ]),
        ),
      ),
    );

    openDaily();
    await screen.findByRole("button", { name: /^Indoor ride, .*counts/ });

    expect(screen.queryByTitle(/^Heart rate:/)).toBeNull();
  });

  it("writes the weekdays and days the memory remembers in words", async () => {
    const memory = memoryView();
    const practice = {
      name: "Practice",
      kind: "practice" as const,
      sport: "water_polo" as const,
      start: null,
      duration_minutes: null,
      intensity: null,
    };
    apiServer.use(
      http.get("/api/v1/memory", () =>
        HttpResponse.json({
          ...memory,
          constraints: {
            ...memory.constraints,
            weekly_commitments: [
              { ...practice, weekdays: ["tuesday", "thursday"], skipped_dates: [] },
            ],
          },
          upcoming_dated_commitments: [{ ...practice, name: "Match", date: "2026-11-28" }],
        }),
      ),
    );

    openDaily();
    await showTab(MEMORY_TAB);

    expect(await screen.findByText("Practice, Tuesday, Thursday")).toBeInTheDocument();
    expect(screen.getByText("Saturday 28 November")).toBeInTheDocument();
  });
});
