/**
 * Tests of the identifiers drawn for messages.
 */
import { describe, expect, it } from "vitest";

import { newMessageId } from "./messageId";

/** Shape of a version 4 UUID of the RFC 4122 variant, the one the API accepts. */
const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

describe("newMessageId", () => {
  it("draws a different version 4 UUID each time", () => {
    const drawn = Array.from({ length: 50 }, newMessageId);

    expect(drawn.every((identifier) => UUID_V4.test(identifier))).toBe(true);
    expect(new Set(drawn).size).toBe(drawn.length);
  });
});
