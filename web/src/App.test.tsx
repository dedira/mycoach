/**
 * Tests of the web app's root component.
 */
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "./App";

describe("App", () => {
  it("shows the app's name", () => {
    render(<App />);

    expect(screen.getByRole("heading", { name: "MyCoach" })).toBeInTheDocument();
  });
});
