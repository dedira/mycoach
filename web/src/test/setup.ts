/**
 * Set up every test: DOM assertions, and a simulated API server that fails any
 * request a test did not expect, so no test reaches a real server.
 */
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll } from "vitest";

/** The simulated API server; each test declares the answers it needs with `use`. */
export const apiServer = setupServer();

beforeAll(() => {
  apiServer.listen({ onUnhandledFrame: "error" });
});

afterEach(() => {
  apiServer.resetHandlers();
  sessionStorage.clear();
  cleanup();
});

afterAll(() => {
  apiServer.close();
});
