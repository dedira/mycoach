/**
 * Tests of what a failed read says, rendered with the reads as the query hooks give them.
 */
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Problem } from "../api/errors";
import { ReadProblem } from "./ReadProblem";

/** What the read failed with. */
const AWAY: Problem = { kind: "unavailable", detail: "A service is away." };

/** What a refresh that failed says. */
const STALE = "Could not refresh: this may be out of date.";

describe("ReadProblem", () => {
  it("says why nothing could be read", () => {
    render(
      <ReadProblem read={{ data: undefined, isError: true, isRefetchError: false, error: AWAY }} />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(AWAY.detail);
  });

  it("says what is shown may be out of date when a refresh failed", () => {
    render(<ReadProblem read={{ data: {}, isError: true, isRefetchError: true, error: AWAY }} />);

    expect(screen.getByRole("status")).toHaveTextContent(STALE);
    expect(screen.queryByText(AWAY.detail)).toBeNull();
  });

  it("says nothing when the read did not fail", () => {
    const { container } = render(
      <ReadProblem read={{ data: {}, isError: false, isRefetchError: false, error: null }} />,
    );

    expect(container).toBeEmptyDOMElement();
  });
});
