/**
 * Set up every test: DOM assertions, a simulated API server that fails any request a
 * test did not expect, so no test reaches a real server, and the app in English, so the
 * tests assert behaviour and not language.
 */
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, vi } from "vitest";

import { LANGUAGE_STORAGE_KEY } from "../i18n/language";
import {
  activityPage,
  dueToday,
  memoryView,
  plannedWeek,
  recordedFacts,
  seasonOutline,
} from "./records";

/**
 * The athlete's now in every test: a day of the year of the records, so a day they hold
 * is written without its year whatever the day the tests run.
 */
export const TEST_NOW = new Date(2026, 11, 4, 12);

/** The answer when no message was ever sent. */
const NEVER_SENT = { kind: "not_found", detail: "No message was sent yet." };

/** The answer when the week was never planned again. */
export const NEVER_REPLANNED = {
  kind: "not_found",
  detail: "No week replan job was asked for yet.",
};

/** The answer when no fetch was ever asked for. */
const NEVER_FETCHED = { kind: "not_found", detail: "No fetch was asked for yet." };

/**
 * The simulated API server. Every read of the daily view answers with an empty record
 * by default; each test declares the answers it needs with `use`.
 */
export const apiServer = setupServer(
  http.get("/api/v1/today", () => HttpResponse.json(dueToday())),
  http.get("/api/v1/activities", () => HttpResponse.json(activityPage())),
  http.get("/api/v1/weeks/:week", () => HttpResponse.json(plannedWeek())),
  http.get("/api/v1/memory", () => HttpResponse.json(memoryView())),
  http.get("/api/v1/facts", () => HttpResponse.json(recordedFacts())),
  http.get("/api/v1/messages/latest", () => HttpResponse.json(NEVER_SENT, { status: 404 })),
  http.get("/api/v1/fetches/latest", () => HttpResponse.json(NEVER_FETCHED, { status: 404 })),
  http.get("/api/v1/load/weeks", () => HttpResponse.json({ weeks: [] })),
  http.get("/api/v1/season", () => HttpResponse.json(seasonOutline())),
  http.get("/api/v1/week-replans/latest", () =>
    HttpResponse.json(NEVER_REPLANNED, { status: 404 }),
  ),
);

beforeAll(() => {
  apiServer.listen({ onUnhandledFrame: "error" });
});

beforeEach(() => {
  localStorage.setItem(LANGUAGE_STORAGE_KEY, "en");
  vi.useFakeTimers({ toFake: ["Date"], now: TEST_NOW, shouldAdvanceTime: true });
});

afterEach(() => {
  vi.useRealTimers();
  apiServer.resetHandlers();
  apiServer.events.removeAllListeners();
  sessionStorage.clear();
  localStorage.clear();
  cleanup();
  document.documentElement.lang = "";
});

afterAll(() => {
  apiServer.close();
});
