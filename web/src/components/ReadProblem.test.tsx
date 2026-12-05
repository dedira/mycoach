/**
 * Tests of what a failed read says, rendered with the reads as the query hooks give them.
 */
import { render, screen } from "@testing-library/react";
import { problem, wordsOf } from "../test/problems";
import { describe, expect, it } from "vitest";

import type { Problem } from "../api/errors";
import { LanguageProvider } from "../i18n/LanguageProvider";
import { ReadProblem } from "./ReadProblem";

/** What the read failed with. */
const AWAY: Problem = problem("unavailable", "model_unavailable");

/** What a refresh that failed says. */
const STALE = "Could not refresh: this may be out of date.";

/** Renders inside the language of the app, as the app does. */
const IN_LANGUAGE = { wrapper: LanguageProvider };

describe("ReadProblem", () => {
  it("says why nothing could be read", () => {
    render(
      <ReadProblem read={{ data: undefined, isError: true, isRefetchError: false, error: AWAY }} />,
      IN_LANGUAGE,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(wordsOf(AWAY));
  });

  it("says what is shown may be out of date when a refresh failed", () => {
    render(
      <ReadProblem read={{ data: {}, isError: true, isRefetchError: true, error: AWAY }} />,
      IN_LANGUAGE,
    );

    expect(screen.getByRole("status")).toHaveTextContent(STALE);
    expect(screen.queryByText(wordsOf(AWAY))).toBeNull();
  });

  it("says nothing when the read did not fail", () => {
    const { container } = render(
      <ReadProblem read={{ data: {}, isError: false, isRefetchError: false, error: null }} />,
      IN_LANGUAGE,
    );

    expect(container).toBeEmptyDOMElement();
  });
});
