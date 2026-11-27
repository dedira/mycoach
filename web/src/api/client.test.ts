/**
 * Tests of the API client against a simulated server answering with the contract's
 * records.
 */
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { apiServer } from "../test/setup";
import { createApiClient } from "./client";
import type { components } from "./schema";

/** Origin of the simulated API server. */
const ORIGIN = "http://api.test";

describe("createApiClient", () => {
  it("reads the health route as a typed record", async () => {
    const health: components["schemas"]["Health"] = { status: "ok" };
    apiServer.use(http.get(`${ORIGIN}/api/v1/health`, () => HttpResponse.json(health)));

    const { data, error } = await createApiClient(ORIGIN).GET("/api/v1/health");

    expect(error).toBeUndefined();
    expect(data).toEqual(health);
  });

  it("gives an error answer as the contract's problem record", async () => {
    const problem: components["schemas"]["Problem"] = {
      kind: "internal",
      detail: "The server failed: see its log.",
    };
    apiServer.use(
      http.get(`${ORIGIN}/api/v1/facts`, () => HttpResponse.json(problem, { status: 500 })),
    );

    const { data, error } = await createApiClient(ORIGIN).GET("/api/v1/facts");

    expect(data).toBeUndefined();
    expect(error).toEqual(problem);
  });
});
