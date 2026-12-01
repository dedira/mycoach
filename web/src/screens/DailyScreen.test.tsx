/**
 * Tests of the daily view against a simulated API answering with the contract's
 * records: the week, today's brief and debrief, the memory and the recent facts.
 */
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { components } from "../api/schema";
import { isoDay } from "../daily/days";
import type { Problem } from "../api/errors";
import { apiServer } from "../test/setup";
import {
  dueToday,
  memoryView,
  plannedSession,
  plannedWeek,
  ratedEffort,
  recordedFacts,
  unratedSession,
} from "../test/records";

type FactRemoval = components["schemas"]["FactRemoval"];

/**
 * Build what is due today: the indoor ride of 26 November waits for its effort.
 *
 * @returns What is due.
 */
function todayWithRide() {
  return dueToday({
    to_ask: [unratedSession()],
    ask: {
      question: "How hard did each one feel, from 1 to 10? Answer in one message",
      example_answer: "RPE 5 pour le vélo d'hier",
    },
    answer_words: { cycling: "vélo" },
  });
}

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

    const week = await screen.findByRole("heading", { name: "This week, from 2026-11-23" });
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

  it("briefs the session planned today", async () => {
    const today = isoDay(new Date());
    apiServer.use(
      http.get("/api/v1/weeks/:week", () =>
        HttpResponse.json(
          plannedWeek([plannedSession({ day: today, title: "Easy run", zone: 2 })]),
        ),
      ),
    );

    openDaily();

    expect(await screen.findByRole("heading", { name: "Easy run" })).toBeInTheDocument();
    expect(screen.getAllByText("Easy · zone 2").length).toBeGreaterThan(0);
  });

  it("records a tapped effort through the API, says it is saved, and reads today again", async () => {
    let todayReads = 0;
    let sent: unknown;
    apiServer.use(
      http.get("/api/v1/today", () => {
        todayReads += 1;
        return HttpResponse.json(todayWithRide());
      }),
      http.post("/api/v1/efforts", async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(ratedEffort(5));
      }),
    );

    openDaily();

    const five = await screen.findByRole("button", { name: "Effort 5 of 10, moderate" });
    expect(screen.getByRole("button", { name: "Effort 9 of 10, maximal" })).toBeInTheDocument();
    const debrief = screen.getByRole("region", { name: "Debrief" });
    expect(within(debrief).queryByText("mock")).toBeNull();
    fireEvent.click(five);

    expect(await screen.findByText(/Saved for .*: 5\/10/)).toBeInTheDocument();
    expect(five).toHaveAttribute("aria-pressed", "true");
    expect(sent).toMatchObject({ activity_id: "1", effort: 5 });
    await waitFor(() => {
      expect(todayReads).toBeGreaterThan(1);
    });
  });

  it("shows an effort estimated from heart rate apart, and corrects it in one tap", async () => {
    let sent: unknown;
    const estimated = unratedSession({
      effort: 5,
      effort_source: "heart_rate",
      lowest_effort: 4,
      highest_effort: 6,
    });
    apiServer.use(
      http.get("/api/v1/today", () =>
        HttpResponse.json(dueToday({ estimated: [estimated], answer_words: { cycling: "vélo" } })),
      ),
      http.post("/api/v1/efforts", async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(ratedEffort(7));
      }),
    );

    openDaily();

    const group = await screen.findByRole("group", { name: "Estimated efforts" });
    expect(within(group).getByText(/Estimated from heart rate: 5\/10/)).toBeInTheDocument();
    expect(screen.queryByText(/Nothing to debrief/)).toBeNull();
    fireEvent.click(within(group).getByRole("button", { name: "Effort 7 of 10, high" }));

    expect(await screen.findByText(/Saved for .*: 7\/10/)).toBeInTheDocument();
    expect(sent).toMatchObject({ activity_id: "1", effort: 7 });
  });

  it("shows the estimate of an activity no tap can reach, with its measure", async () => {
    const unreachable = unratedSession({
      effort: 5,
      effort_source: "power",
      lowest_effort: 4,
      highest_effort: 6,
    });
    apiServer.use(
      http.get("/api/v1/today", () => HttpResponse.json(dueToday({ cannot_reach: [unreachable] }))),
    );

    openDaily();

    expect(await screen.findByText(/estimated from power 5\/10 \(4-6\)/)).toBeInTheDocument();
  });

  it("reads today again when a tap finds the activity out of reach", async () => {
    const gone: Problem = { kind: "not_found", detail: "No recorded activity a rating can reach." };
    let todayReads = 0;
    apiServer.use(
      http.get("/api/v1/today", () => {
        todayReads += 1;
        return HttpResponse.json(todayReads === 1 ? todayWithRide() : dueToday());
      }),
      http.post("/api/v1/efforts", () => HttpResponse.json(gone, { status: 404 })),
    );

    openDaily();
    fireEvent.click(await screen.findByRole("button", { name: "Effort 5 of 10, moderate" }));

    expect(await screen.findByText(/Nothing to debrief/)).toBeInTheDocument();
    expect(todayReads).toBeGreaterThan(1);
  });

  it("draws a new tap after a refused one, even for the same effort", async () => {
    const removed: Problem = { kind: "conflict", detail: "The effort of this tap was removed." };
    const tapIds: string[] = [];
    apiServer.use(
      http.get("/api/v1/today", () => HttpResponse.json(todayWithRide())),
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
    fireEvent.click(await screen.findByRole("button", { name: "Effort 5 of 10, moderate" }));
    expect(await screen.findByText(removed.detail)).toBeInTheDocument();
    fireEvent.click(await screen.findByRole("button", { name: "Effort 5 of 10, moderate" }));

    expect(await screen.findByText(/Saved for .*: 5\/10/)).toBeInTheDocument();
    expect(tapIds).toHaveLength(2);
    expect(tapIds[1]).not.toBe(tapIds[0]);
  });

  it("sends the same tap again under the same identifier after a failed send", async () => {
    const busy: Problem = { kind: "busy", detail: "Another write held the lock too long." };
    const tapIds: string[] = [];
    apiServer.use(
      http.get("/api/v1/today", () => HttpResponse.json(todayWithRide())),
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
    fireEvent.click(await screen.findByRole("button", { name: "Effort 5 of 10, moderate" }));
    expect(await screen.findByText(busy.detail)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Effort 5 of 10, moderate" }));

    expect(await screen.findByText(/Saved for .*: 5\/10/)).toBeInTheDocument();
    expect(tapIds).toHaveLength(2);
    expect(tapIds[1]).toBe(tapIds[0]);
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
    fireEvent.click(await screen.findByRole("button", { name: /Remove: check-in/ }));

    await waitFor(() => {
      expect(sent).toEqual([{ facts: [{ index: 0, fact }] }]);
    });
  });

  it("keeps the other parts working when one cannot show its data", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    apiServer.use(
      http.get("/api/v1/today", () =>
        HttpResponse.json(
          dueToday({
            to_ask: [unratedSession({ day: "2026-02-30" })],
            ask: { question: "q", example_answer: "e" },
          }),
        ),
      ),
    );

    openDaily();

    expect(await screen.findByText(/cannot read: 2026-02-30/)).toBeInTheDocument();
    expect(screen.getByLabelText("Message to the coach")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Waiting for you" })).toBeInTheDocument();
    spy.mockRestore();
  });

  it("reads a failed part afresh when the Today link is followed", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const ask = { question: "q", example_answer: "e" };
    apiServer.use(
      http.get("/api/v1/today", () =>
        HttpResponse.json(dueToday({ to_ask: [unratedSession({ day: "2026-02-30" })], ask })),
      ),
    );
    openDaily();
    await screen.findByText(/cannot read: 2026-02-30/);
    apiServer.use(
      http.get("/api/v1/today", () =>
        HttpResponse.json(dueToday({ to_ask: [unratedSession()], ask })),
      ),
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
      http.get("/api/v1/today", () =>
        HttpResponse.json(
          dueToday({
            to_ask: [unratedSession()],
            ask: { question: "<b>How hard</b>", example_answer: "<img src=x onerror=alert(1)>" },
          }),
        ),
      ),
    );

    openDaily();

    expect(await screen.findByText("<img src=x onerror=alert(1)>")).toBeInTheDocument();
    expect(document.querySelector("img")).toBeNull();
    expect(document.querySelector("b")).toBeNull();
  });

  it("reads the memory again once a message is processed", async () => {
    let memoryReads = 0;
    apiServer.use(
      http.get("/api/v1/memory", () => {
        memoryReads += 1;
        return HttpResponse.json(memoryView());
      }),
      ...processedMessage(),
    );

    openDaily();
    await screen.findByRole("heading", { name: "Waiting for you" });
    const readsBefore = memoryReads;
    sendMessage("Rest on Mondays");

    await waitFor(() => {
      expect(memoryReads).toBeGreaterThan(readsBefore);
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
      http.get("/api/v1/today", async () => {
        await screen.findByText("Nothing waits for you.");
        return HttpResponse.json(
          dueToday({
            to_ask: [unratedSession({ day: "2026-02-30" })],
            ask: { question: "q", example_answer: "e" },
          }),
        );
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
    fireEvent.click(await screen.findByRole("button", { name: "Not now" }));

    expect(await screen.findByText("Nothing waits for you.")).toBeInTheDocument();
  });

  it("reads the week again once a fact is removed, since its checks read the facts", async () => {
    let weekReads = 0;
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
    );

    openDaily();
    const button = await screen.findByRole("button", { name: /Remove: check-in/ });
    const readsBefore = weekReads;
    fireEvent.click(button);

    await waitFor(() => {
      expect(weekReads).toBeGreaterThan(readsBefore);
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
});
