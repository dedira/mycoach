/**
 * Tests of the Chat screen against a simulated API answering with the contract's
 * records.
 */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { App } from "../App";
import { POLL_MS } from "../chat/Exchange";
import type { Problem } from "../api/errors";
import type { components } from "../api/schema";
import { apiServer } from "../test/setup";
import { dueToday, messageJob, messageReply } from "../test/records";

type MessageSent = components["schemas"]["MessageSent"];

/** Address of the messages. */
const MESSAGES = "/api/v1/messages";

/** The answer when no message was ever sent. */
const NEVER_SENT: Problem = { kind: "not_found", detail: "No message was sent yet." };

/** Longest wait for a message processed after one poll. */
const AFTER_A_POLL = { timeout: 3_000 };

/** A poll and a half: long enough for one more poll to have been sent, if any. */
const LONGER_THAN_A_POLL_MS = POLL_MS * 1.5;

/**
 * Open the app on its Chat screen.
 *
 * @param latest - The answer for the last message sent, none by default.
 */
function openChat(latest: object = NEVER_SENT): void {
  const status = latest === NEVER_SENT ? 404 : 200;
  apiServer.use(http.get(`${MESSAGES}/latest`, () => HttpResponse.json(latest, { status })));
  window.history.pushState({}, "", "/chat");
  render(<App retryDelayMs={0} />);
}

/**
 * Write a message and send it.
 *
 * @param text - The athlete's words.
 */
function write(text: string): void {
  fireEvent.change(screen.getByLabelText("Message to the coach"), { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: /Send/ }));
}

describe("ChatScreen", () => {
  it("opens on the last message sent, with what the coach recorded", async () => {
    openChat(
      messageJob({
        status: "succeeded",
        result: messageReply("Pas dormi, jambes lourdes", {
          facts: [
            {
              kind: "check_in",
              message_id: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
              day: "2026-11-27",
              sleep_quality: "poor",
              heavy_legs: true,
            },
          ],
        }),
      }),
    );
    apiServer.use(
      http.get(`${MESSAGES}/job-1`, () =>
        HttpResponse.json(
          messageJob({
            status: "succeeded",
            result: messageReply("Pas dormi, jambes lourdes", {
              facts: [
                {
                  kind: "check_in",
                  message_id: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
                  day: "2026-11-27",
                  sleep_quality: "poor",
                  heavy_legs: true,
                },
              ],
            }),
          }),
        ),
      ),
    );

    expect(await screen.findByText("Pas dormi, jambes lourdes")).toBeInTheDocument();
    expect(
      await screen.findByText("check-in, Friday 27 November: poor sleep, heavy legs: yes"),
    ).toBeInTheDocument();
  });

  it("keeps the box to write in when the last reply cannot be shown", async () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const unreadable = messageJob({
      status: "succeeded",
      result: messageReply("Bonjour", {
        facts: [
          {
            kind: "unavailability",
            message_id: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
            day: "2026-02-30",
          },
        ],
      }),
    });
    openChat(unreadable);
    apiServer.use(http.get(`${MESSAGES}/job-1`, () => HttpResponse.json(unreadable)));

    expect(await screen.findByRole("alert")).toHaveTextContent("cannot read: 2026-02-30");
    expect(screen.getByLabelText("Message to the coach")).toBeInTheDocument();
    spy.mockRestore();
  });

  it("opens empty when no message was ever sent", async () => {
    let asked = false;
    apiServer.use(
      http.get(`${MESSAGES}/latest`, () => {
        asked = true;
        return HttpResponse.json(NEVER_SENT, { status: 404 });
      }),
    );
    window.history.pushState({}, "", "/chat");
    render(<App retryDelayMs={0} />);

    await waitFor(() => {
      expect(asked).toBe(true);
    });
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("keeps the words while they are being sent, then clears them", async () => {
    openChat();
    let answer: (() => void) | undefined;
    apiServer.use(
      http.post(
        MESSAGES,
        () =>
          new Promise<Response>((resolve) => {
            answer = () => {
              resolve(HttpResponse.json(messageJob({ job_id: "job-7" }), { status: 202 }));
            };
          }),
      ),
      http.get(`${MESSAGES}/job-7`, () => HttpResponse.json(messageJob({ job_id: "job-7" }))),
    );

    write("Séance annulée");

    await waitFor(() => {
      expect(screen.getByLabelText("Message to the coach")).toHaveAttribute("readonly");
    });
    answer?.();
    expect(await screen.findByText("Séance annulée")).toBeInTheDocument();
    expect(screen.getByLabelText("Message to the coach")).not.toHaveAttribute("readonly");
  });

  it("stops asking about a job the server no longer knows", async () => {
    openChat();
    let reads = 0;
    apiServer.use(
      http.post(MESSAGES, () =>
        HttpResponse.json(messageJob({ job_id: "job-8" }), { status: 202 }),
      ),
      http.get(`${MESSAGES}/job-8`, () => {
        reads += 1;
        return HttpResponse.json({ kind: "not_found", detail: "No such job." } satisfies Problem, {
          status: 404,
        });
      }),
    );

    write("Bonjour");

    expect(await screen.findByRole("alert")).toHaveTextContent("No such job.");
    await new Promise((resolve) => setTimeout(resolve, LONGER_THAN_A_POLL_MS));
    expect(reads).toBe(1);
  });

  it("shows the message at once, then what the coach recorded once it is processed", async () => {
    openChat();
    let polls = 0;
    apiServer.use(
      http.post(MESSAGES, () =>
        HttpResponse.json(messageJob({ job_id: "job-2" }), { status: 202 }),
      ),
      http.get(`${MESSAGES}/job-2`, () => {
        polls += 1;
        const isDone = polls > 1;
        return HttpResponse.json(
          isDone
            ? messageJob({
                job_id: "job-2",
                status: "succeeded",
                result: messageReply("RPE 5 pour le vélo d'hier"),
              })
            : messageJob({ job_id: "job-2", status: "running" }),
        );
      }),
    );

    write("RPE 5 pour le vélo d'hier");

    expect(await screen.findByText("RPE 5 pour le vélo d'hier")).toBeInTheDocument();
    expect(await screen.findByText("The coach is reading your message.")).toBeInTheDocument();
    expect(
      await screen.findByText("Nothing to record from your message.", {}, AFTER_A_POLL),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Message to the coach")).toHaveValue("");
  });

  it("says what to do when the coach could not understand a message", async () => {
    openChat();
    apiServer.use(
      http.post(MESSAGES, () =>
        HttpResponse.json(messageJob({ job_id: "job-3" }), { status: 202 }),
      ),
      http.get(`${MESSAGES}/job-3`, () =>
        HttpResponse.json(
          messageJob({
            job_id: "job-3",
            status: "succeeded",
            result: messageReply("???", { outcome: "not_understood" }),
          }),
        ),
      ),
    );

    write("???");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Your message is saved, but the coach could not understand it. Rephrase it and send it again.",
    );
  });

  it("shows what the coach proposes to remember, and what it does not", async () => {
    openChat();
    apiServer.use(
      http.post(MESSAGES, () =>
        HttpResponse.json(messageJob({ job_id: "job-4" }), { status: 202 }),
      ),
      http.get(`${MESSAGES}/job-4`, () =>
        HttpResponse.json(
          messageJob({
            job_id: "job-4",
            status: "succeeded",
            result: messageReply("Sortie longue le dimanche", {
              proposals: [
                {
                  description: "long runs on Sunday",
                  proposal: {
                    proposal_id: "p-1",
                    message_id: "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e",
                    proposed_at: "2026-11-27T08:00:00+01:00",
                    description: "long runs on Sunday",
                    update: {
                      kind: "preference",
                      long_run_weekdays: ["sunday"],
                      rest_weekdays: null,
                    },
                  },
                  not_proposed_because: null,
                },
                {
                  description: "no running on Sunday",
                  proposal: null,
                  not_proposed_because: "it is already remembered",
                },
              ],
            }),
          }),
        ),
      ),
    );

    write("Sortie longue le dimanche");

    expect(
      await screen.findByText("To remember, once you accept it: long runs on Sunday"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Not proposed for memory, no running on Sunday: it is already remembered"),
    ).toBeInTheDocument();
  });

  it("sends a message again under the same identifier, so it is never processed twice", async () => {
    openChat();
    const sent: MessageSent[] = [];
    const busy: Problem = { kind: "busy", detail: "The coach is busy, try again." };
    apiServer.use(
      http.post(MESSAGES, async ({ request }) => {
        sent.push((await request.json()) as MessageSent);
        const isFirst = sent.length === 1;
        return isFirst
          ? HttpResponse.json(busy, { status: 503 })
          : HttpResponse.json(messageJob({ job_id: "job-5" }), { status: 202 });
      }),
      http.get(`${MESSAGES}/job-5`, () => HttpResponse.json(messageJob({ job_id: "job-5" }))),
    );

    write("Séance annulée");
    expect(await screen.findByRole("alert")).toHaveTextContent("The coach is busy, try again.");
    fireEvent.click(screen.getByRole("button", { name: "Send again" }));

    expect(await screen.findByText("Séance annulée")).toBeInTheDocument();
    expect(sent.map((message) => message.message_id)).toEqual([
      sent[0]?.message_id,
      sent[0]?.message_id,
    ]);
  });

  it("keeps the identifier when words edited after a failure end up the same", async () => {
    openChat();
    const sent: MessageSent[] = [];
    apiServer.use(
      http.post(MESSAGES, async ({ request }) => {
        sent.push((await request.json()) as MessageSent);
        return HttpResponse.json(
          { kind: "busy", detail: "The coach is busy, try again." } satisfies Problem,
          { status: 503 },
        );
      }),
    );

    write("Séance annulée");
    await screen.findByRole("alert");
    write("Séance annulée ");
    await waitFor(() => {
      expect(sent).toHaveLength(2);
    });

    expect(sent[1]?.message_id).toBe(sent[0]?.message_id);
  });

  it("keeps asking about a job while the server is busy", async () => {
    openChat();
    let reads = 0;
    apiServer.use(
      http.post(MESSAGES, () =>
        HttpResponse.json(messageJob({ job_id: "job-9" }), { status: 202 }),
      ),
      http.get(`${MESSAGES}/job-9`, () => {
        reads += 1;
        const isBusy = reads <= 3;
        return isBusy
          ? HttpResponse.json({ kind: "busy", detail: "Busy." } satisfies Problem, { status: 503 })
          : HttpResponse.json(
              messageJob({ job_id: "job-9", status: "succeeded", result: messageReply("Bonjour") }),
            );
      }),
    );

    write("Bonjour");

    expect(
      await screen.findByText("Nothing to record from your message.", {}, AFTER_A_POLL),
    ).toBeInTheDocument();
  });

  it("makes a new message of one whose words changed after it could not be sent", async () => {
    openChat();
    const sent: MessageSent[] = [];
    apiServer.use(
      http.post(MESSAGES, async ({ request }) => {
        sent.push((await request.json()) as MessageSent);
        return HttpResponse.json(
          { kind: "busy", detail: "The coach is busy, try again." } satisfies Problem,
          { status: 503 },
        );
      }),
    );

    write("Séance annulée");
    await screen.findByRole("alert");
    write("Séance annulée demain");
    await screen.findByRole("alert");

    expect(new Set(sent.map((message) => message.message_id)).size).toBe(2);
  });

  it("sends a message once when Send is pressed twice at once", async () => {
    openChat();
    const sent: MessageSent[] = [];
    apiServer.use(
      http.post(MESSAGES, async ({ request }) => {
        sent.push((await request.json()) as MessageSent);
        return HttpResponse.json(messageJob({ job_id: "job-10" }), { status: 202 });
      }),
      http.get(`${MESSAGES}/job-10`, () => HttpResponse.json(messageJob({ job_id: "job-10" }))),
    );
    fireEvent.change(screen.getByLabelText("Message to the coach"), {
      target: { value: "Bonjour" },
    });

    const form = screen.getByRole("button", { name: "Send" }).closest("form");
    if (form === null) {
      throw new Error("The composer has no form");
    }
    fireEvent.submit(form);
    fireEvent.submit(form);

    expect(await screen.findByText("Bonjour")).toBeInTheDocument();
    expect(sent).toHaveLength(1);
  });

  it("keeps the conversation when the Chat link is followed again", async () => {
    openChat();
    apiServer.use(
      http.post(MESSAGES, () =>
        HttpResponse.json(messageJob({ job_id: "job-11" }), { status: 202 }),
      ),
      http.get(`${MESSAGES}/job-11`, () => HttpResponse.json(messageJob({ job_id: "job-11" }))),
    );
    write("Bonjour");
    await screen.findByText("Bonjour");

    fireEvent.click(screen.getByRole("link", { name: "Chat" }));

    expect(screen.getByText("Bonjour")).toBeInTheDocument();
  });

  it("stops asking about a job the server forgot after reading it once", async () => {
    openChat();
    let reads = 0;
    apiServer.use(
      http.post(MESSAGES, () =>
        HttpResponse.json(messageJob({ job_id: "job-12" }), { status: 202 }),
      ),
      http.get(`${MESSAGES}/job-12`, () => {
        reads += 1;
        const isKnown = reads === 1;
        return isKnown
          ? HttpResponse.json(messageJob({ job_id: "job-12", status: "running" }))
          : HttpResponse.json({ kind: "not_found", detail: "No such job." } satisfies Problem, {
              status: 404,
            });
      }),
    );

    write("Bonjour");

    expect(await screen.findByText("No such job.", {}, AFTER_A_POLL)).toBeInTheDocument();
    expect(screen.queryByText("The coach is reading your message.")).toBeNull();
    const readsWhenForgotten = reads;
    await new Promise((resolve) => setTimeout(resolve, LONGER_THAN_A_POLL_MS));
    expect(reads).toBe(readsWhenForgotten);
  });

  it("keeps asking about a job while the server fails", async () => {
    openChat();
    let reads = 0;
    apiServer.use(
      http.post(MESSAGES, () =>
        HttpResponse.json(messageJob({ job_id: "job-13" }), { status: 202 }),
      ),
      http.get(`${MESSAGES}/job-13`, () => {
        reads += 1;
        const isFailing = reads === 1;
        return isFailing
          ? new HttpResponse("<html>Bad gateway</html>", { status: 502 })
          : HttpResponse.json(
              messageJob({
                job_id: "job-13",
                status: "succeeded",
                result: messageReply("Bonjour"),
              }),
            );
      }),
    );

    write("Bonjour");

    expect(
      await screen.findByText("Nothing to record from your message.", {}, AFTER_A_POLL),
    ).toBeInTheDocument();
  });

  it("says a send was refused and sends it next under a new identifier", async () => {
    openChat();
    const sent: MessageSent[] = [];
    apiServer.use(
      http.post(MESSAGES, async ({ request }) => {
        sent.push((await request.json()) as MessageSent);
        const isFirst = sent.length === 1;
        return isFirst
          ? HttpResponse.json(
              {
                kind: "conflict",
                detail: "A job of another kind has this identifier.",
              } satisfies Problem,
              { status: 409 },
            )
          : HttpResponse.json(messageJob({ job_id: "job-14" }), { status: 202 });
      }),
      http.get(`${MESSAGES}/job-14`, () => HttpResponse.json(messageJob({ job_id: "job-14" }))),
    );

    write("Bonjour");
    expect(await screen.findByRole("alert")).toHaveTextContent("A job of another kind");
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("Bonjour")).toBeInTheDocument();
    expect(sent[1]?.message_id).not.toBe(sent[0]?.message_id);
  });

  it("stops asking about a job the API fails on for good", async () => {
    openChat();
    let reads = 0;
    apiServer.use(
      http.post(MESSAGES, () =>
        HttpResponse.json(messageJob({ job_id: "job-15" }), { status: 202 }),
      ),
      http.get(`${MESSAGES}/job-15`, () => {
        reads += 1;
        return HttpResponse.json(
          { kind: "internal", detail: "The server failed: see its log." } satisfies Problem,
          { status: 500 },
        );
      }),
    );

    write("Bonjour");

    expect(await screen.findByText("The server failed: see its log.")).toBeInTheDocument();
    const readsWhenFailed = reads;
    await new Promise((resolve) => setTimeout(resolve, LONGER_THAN_A_POLL_MS));
    expect(reads).toBe(readsWhenFailed);
  });

  it("warns that edited words make a new message when the earlier answer was lost", async () => {
    openChat();
    apiServer.use(http.post(MESSAGES, () => HttpResponse.error()));

    write("Rode 45 min");
    await screen.findByRole("alert");
    fireEvent.change(screen.getByLabelText("Message to the coach"), {
      target: { value: "Rode 45 min easy" },
    });

    expect(screen.getByRole("status")).toHaveTextContent("may already be with the coach");
  });

  it("keeps warning after a lost answer even when sending again then fails", async () => {
    openChat();
    let posts = 0;
    apiServer.use(
      http.post(MESSAGES, () => {
        posts += 1;
        const isFirst = posts === 1;
        return isFirst
          ? HttpResponse.error()
          : HttpResponse.json({ kind: "busy", detail: "Busy." } satisfies Problem, { status: 503 });
      }),
    );

    write("Rode 45 min");
    await screen.findByRole("alert");
    fireEvent.click(screen.getByRole("button", { name: "Send again" }));
    await waitFor(() => {
      expect(posts).toBe(2);
    });
    await screen.findByText("Busy.");
    fireEvent.change(screen.getByLabelText("Message to the coach"), {
      target: { value: "Rode 45 min easy" },
    });

    expect(screen.getByRole("status")).toHaveTextContent("may already be with the coach");
  });

  it("sends words that may already be with the coach under their first identifier", async () => {
    openChat();
    const sent: MessageSent[] = [];
    apiServer.use(
      http.post(MESSAGES, async ({ request }) => {
        sent.push((await request.json()) as MessageSent);
        const isFirst = sent.length === 1;
        return isFirst
          ? HttpResponse.error()
          : HttpResponse.json({ kind: "invalid", detail: "Too long." } satisfies Problem, {
              status: 422,
            });
      }),
    );

    write("Rode 45 min");
    await screen.findByRole("alert");
    write("Rode 45 min easy");
    await screen.findByText("Too long.");
    write("Rode 45 min");
    await waitFor(() => {
      expect(sent).toHaveLength(3);
    });

    expect(sent[2]?.message_id).toBe(sent[0]?.message_id);
    expect(sent[1]?.message_id).not.toBe(sent[0]?.message_id);
  });

  it("draws a new identifier when the one of a lost answer turns out to be taken", async () => {
    openChat();
    const sent: MessageSent[] = [];
    apiServer.use(
      http.post(MESSAGES, async ({ request }) => {
        sent.push((await request.json()) as MessageSent);
        if (sent.length === 1) {
          return HttpResponse.error();
        }
        const isSecond = sent.length === 2;
        return isSecond
          ? HttpResponse.json({ kind: "conflict", detail: "Taken." } satisfies Problem, {
              status: 409,
            })
          : HttpResponse.json(messageJob({ job_id: "job-16" }), { status: 202 });
      }),
      http.get(`${MESSAGES}/job-16`, () => HttpResponse.json(messageJob({ job_id: "job-16" }))),
    );

    write("Rode 45 min");
    await screen.findByRole("alert");
    fireEvent.click(screen.getByRole("button", { name: "Send again" }));
    await screen.findByText("Taken.");
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("Rode 45 min")).toBeInTheDocument();
    expect(sent[2]?.message_id).not.toBe(sent[0]?.message_id);
  });

  it("reuses the identifier of a lost answer after leaving the chat and coming back", async () => {
    openChat();
    const sent: MessageSent[] = [];
    apiServer.use(
      http.post(MESSAGES, async ({ request }) => {
        sent.push((await request.json()) as MessageSent);
        return HttpResponse.error();
      }),
      http.get("/api/v1/today", () => HttpResponse.json(dueToday())),
    );

    write("Rode 45 min");
    await screen.findByRole("alert");
    fireEvent.click(screen.getByRole("link", { name: "Today" }));
    await screen.findByRole("heading", { name: "Today" });
    fireEvent.click(screen.getByRole("link", { name: "Chat" }));
    write("Rode 45 min");
    await waitFor(() => {
      expect(sent).toHaveLength(2);
    });

    expect(sent[1]?.message_id).toBe(sent[0]?.message_id);
  });

  it("shows why a job failed", async () => {
    openChat();
    apiServer.use(
      http.post(MESSAGES, () =>
        HttpResponse.json(messageJob({ job_id: "job-6" }), { status: 202 }),
      ),
      http.get(`${MESSAGES}/job-6`, () =>
        HttpResponse.json(
          messageJob({
            job_id: "job-6",
            status: "failed",
            failure: {
              kind: "budget_spent",
              detail: "This month's budget for the coach is spent.",
            },
          }),
        ),
      ),
    );

    write("Bonjour");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This month's budget for the coach is spent.",
    );
  });
});
