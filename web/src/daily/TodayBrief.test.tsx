/**
 * Tests of the brief of the day and its actions, against a simulated API answering with
 * the contract's records.
 */
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import type { Problem } from "../api/errors";
import { apiServer } from "../test/setup";
import { briefSession, dueToday, todayBrief } from "../test/records";
import { TODAY_MESSAGES } from "./messages/today";

/** The words the chat box opens with to say what was done instead, in English. */
const INSTEAD_WORDS = TODAY_MESSAGES.en.insteadWords;

/** The brief's card. */
const BRIEF = /^Today/;

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

/**
 * Find today's run in the brief.
 *
 * @returns The session's article.
 */
async function todaysRun(): Promise<HTMLElement> {
  const card = await screen.findByRole("region", { name: BRIEF });
  return within(card).findByRole("article", { name: "Easy run" });
}

describe("TodayBrief", () => {
  it("says the week has no plan when today has no brief", async () => {
    openDaily();

    expect(await screen.findByText(/This week has no plan yet/)).toBeInTheDocument();
  });

  it("shows today's session, why it is there, how to run it and the week's intent", async () => {
    apiServer.use(
      http.get("/api/v1/today", () =>
        HttpResponse.json(
          dueToday(
            {},
            todayBrief([briefSession()], {
              done: [
                { sport: "swimming", duration_minutes: 30, effort: 3, effort_source: "rated" },
              ],
            }),
          ),
        ),
      ),
    );

    openDaily();
    const run = await todaysRun();

    expect(run).toHaveTextContent("Easy · zone 2");
    expect(run).toHaveTextContent("Why today: Keep the legs moving after yesterday's match");
    expect(run).toHaveTextContent("Flat route, conversation pace.");
    expect(screen.getByText(/Done today: Swimming, 30 min, effort 3\/10/)).toBeInTheDocument();
    expect(screen.getByText("This week: Build week, aerobic.")).toBeInTheDocument();
  });

  it("records a session done with the effort tapped, under the version of the brief", async () => {
    const bodies: unknown[] = [];
    apiServer.use(
      http.get("/api/v1/today", () => HttpResponse.json(dueToday({}, todayBrief()))),
      http.post("/api/v1/today/sessions/done", async ({ request }) => {
        bodies.push(await request.json());
        return HttpResponse.json({ fact: { kind: "session" }, recorded: true });
      }),
    );

    openDaily();
    const run = await todaysRun();
    fireEvent.click(within(run).getByRole("button", { name: "Done" }));
    fireEvent.click(within(run).getByRole("button", { name: "Effort 4 of 10, Moderate" }));

    await waitFor(() => {
      expect(bodies).toEqual([
        { tap_id: expect.any(String) as unknown, version: 2, index: 0, effort: 4 },
      ]);
    });
  });

  it("records a session skipped", async () => {
    const bodies: unknown[] = [];
    apiServer.use(
      http.get("/api/v1/today", () => HttpResponse.json(dueToday({}, todayBrief()))),
      http.post("/api/v1/today/sessions/skip", async ({ request }) => {
        bodies.push(await request.json());
        return HttpResponse.json({ fact: { kind: "skipped_session" }, recorded: true });
      }),
    );

    openDaily();
    fireEvent.click(within(await todaysRun()).getByRole("button", { name: "Skipped" }));

    await waitFor(() => {
      expect(bodies).toEqual([{ tap_id: expect.any(String) as unknown, version: 2, index: 0 }]);
    });
  });

  it("opens the chat with words to complete when the athlete does something else", async () => {
    apiServer.use(http.get("/api/v1/today", () => HttpResponse.json(dueToday({}, todayBrief()))));

    openDaily();
    const run = await todaysRun();
    fireEvent.click(screen.getByRole("tab", { name: /Memory/ }));
    fireEvent.click(within(run).getByRole("button", { name: "Something else" }));

    expect(screen.getByRole("tab", { name: /Chat/ })).toHaveAttribute("aria-selected", "true");
    const box = screen.getByRole("textbox");
    expect(box).toHaveValue(INSTEAD_WORDS);
    await waitFor(() => {
      expect(box).toHaveFocus();
    });
  });

  it("offers no action on a session done or skipped", async () => {
    apiServer.use(
      http.get("/api/v1/today", () =>
        HttpResponse.json(dueToday({}, todayBrief([briefSession({ state: "skipped" })]))),
      ),
    );

    openDaily();
    const run = await todaysRun();

    expect(run).toHaveTextContent("Skipped");
    expect(within(run).queryByRole("button", { name: "Done" })).toBeNull();
  });

  it("says why a tap was refused once the week was planned again", async () => {
    const changed: Problem = {
      kind: "conflict",
      detail: "version 2 is no longer the plan of this week: read today again",
    };
    apiServer.use(
      http.get("/api/v1/today", () => HttpResponse.json(dueToday({}, todayBrief()))),
      http.post("/api/v1/today/sessions/skip", () => HttpResponse.json(changed, { status: 409 })),
    );

    openDaily();
    fireEvent.click(within(await todaysRun()).getByRole("button", { name: "Skipped" }));

    expect(await screen.findByText(changed.detail)).toBeInTheDocument();
  });

  it("shows the coach's words as text, never as markup", async () => {
    apiServer.use(
      http.get("/api/v1/today", () =>
        HttpResponse.json(
          dueToday({}, todayBrief([briefSession({ description: "<b>Flat</b> route" })])),
        ),
      ),
    );

    openDaily();
    const run = await todaysRun();

    expect(run).toHaveTextContent("<b>Flat</b> route");
    expect(run.querySelector("b")).toBeNull();
  });

  it("keeps what the athlete was writing when they do something else", async () => {
    apiServer.use(http.get("/api/v1/today", () => HttpResponse.json(dueToday({}, todayBrief()))));

    openDaily();
    const run = await todaysRun();
    fireEvent.change(screen.getByRole("textbox", { name: "Message to the coach" }), {
      target: { value: "a swim with friends" },
    });
    fireEvent.click(within(run).getByRole("button", { name: "Something else" }));

    expect(screen.getByRole("textbox", { name: "Message to the coach" })).toHaveValue(
      `${INSTEAD_WORDS}a swim with friends`,
    );
  });
});
