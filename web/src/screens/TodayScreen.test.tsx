/**
 * Tests of the Today screen against a simulated API answering with the contract's
 * records.
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { Problem } from "../api/errors";
import { apiServer } from "../test/setup";
import { dueToday, unratedSession } from "../test/records";

/** Address of what is due today. */
const TODAY = "/api/v1/today";

/**
 * Open the app on its Today screen, the API answering what is due with a record.
 *
 * @param answer - The record or the error the API answers.
 * @param status - The status of the answer.
 */
function openToday(answer: object, status = 200): void {
  apiServer.use(http.get(TODAY, () => HttpResponse.json(answer, { status })));
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

describe("TodayScreen", () => {
  it("lists the activities without effort and asks in one question with an example", async () => {
    openToday(
      dueToday({
        to_ask: [
          unratedSession(),
          unratedSession({
            day: "2026-11-24",
            sport: "running",
            sport_family: "running",
            activity_id: "2",
            duration_minutes: 52.4,
            distance_km: 10.24,
          }),
        ],
        ask: {
          question: "How hard did each one feel, from 1 to 10? Answer in one message",
          example_answer: "RPE 5 pour le vélo d'hier",
        },
        answer_words: { cycling: "vélo", running: "course" },
      }),
    );

    const items = await screen.findAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      "Thursday 26 November, vélo (indoor_cycling), 45 min",
      "Tuesday 24 November, course (running), 52 min, 10.2 km",
    ]);
    expect(
      screen.getByText(
        "How hard did each one feel, from 1 to 10? Answer in one message, for example:",
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("RPE 5 pour le vélo d'hier")).toBeInTheDocument();
  });

  it("says when there is nothing to debrief", async () => {
    openToday(dueToday());

    expect(
      await screen.findByText("Nothing to debrief: no activity of the last 7 days to ask about."),
    ).toBeInTheDocument();
  });

  it("shows apart the activities an answer cannot reach yet", async () => {
    openToday(dueToday({ cannot_reach: [unratedSession({ sport: null, sport_family: "other" })] }));

    expect(await screen.findByRole("heading", { name: "Not asked yet" })).toBeInTheDocument();
    expect(screen.queryByText(/Nothing to debrief/)).toBeNull();
    expect(screen.getByRole("listitem")).toHaveTextContent(
      "Thursday 26 November, sport unknown, 45 min",
    );
  });

  it("shows the API's own words when it fails", async () => {
    const problem: Problem = { kind: "internal", detail: "The server failed: see its log." };
    openToday(problem, 500);

    expect(await screen.findByRole("alert")).toHaveTextContent("The server failed: see its log.");
  });

  it("says the server failed when it answers an error without a problem", async () => {
    apiServer.use(http.get(TODAY, () => new HttpResponse(null, { status: 502 })));
    window.history.pushState({}, "", "/");
    render(<App retryDelayMs={0} />);

    expect(await screen.findByRole("alert")).toHaveTextContent("The server failed (status 502).");
  });

  it("says the coach cannot be reached when no answer comes", async () => {
    apiServer.use(http.get(TODAY, () => HttpResponse.error()));
    window.history.pushState({}, "", "/");
    render(<App retryDelayMs={0} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The coach cannot be reached. Is the server running?",
    );
  });

  it("keeps the header and says so when a record cannot be shown", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    openToday(
      dueToday({
        to_ask: [unratedSession({ day: "2026-02-30" })],
        ask: { question: "q", example_answer: "e" },
      }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The coach sent a day the app cannot read: 2026-02-30",
    );
    expect(screen.getByRole("heading", { name: "MyCoach" })).toBeInTheDocument();
    spy.mockRestore();
  });

  it("reads the API afresh when a screen that failed is opened again", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const ask = { question: "q", example_answer: "e" };
    openToday(dueToday({ to_ask: [unratedSession({ day: "2026-02-30" })], ask }));
    await screen.findByRole("alert");
    apiServer.use(
      http.get(TODAY, () => HttpResponse.json(dueToday({ to_ask: [unratedSession()], ask }))),
    );

    fireEvent.click(screen.getByRole("link", { name: "Today" }));

    expect(await screen.findByRole("listitem")).toHaveTextContent("Thursday 26 November");
    spy.mockRestore();
  });

  it("writes a failure it did not expect to the console, where its message sends the reader", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    apiServer.use(
      http.get(
        TODAY,
        () => new HttpResponse("{", { headers: { "Content-Type": "application/json" } }),
      ),
    );
    window.history.pushState({}, "", "/");
    render(<App retryDelayMs={0} />);

    expect(await screen.findByRole("alert")).toHaveTextContent("details are in the console");
    expect(spy).toHaveBeenCalled();
    spy.mockRestore();
  });

  it("shows text from the model as text, never as markup", async () => {
    openToday(
      dueToday({
        to_ask: [unratedSession()],
        ask: { question: "<b>How hard</b>", example_answer: "<img src=x onerror=alert(1)>" },
      }),
    );

    expect(await screen.findByText("<img src=x onerror=alert(1)>")).toBeInTheDocument();
    expect(document.querySelector("img")).toBeNull();
    expect(document.querySelector("b")).toBeNull();
  });
});
