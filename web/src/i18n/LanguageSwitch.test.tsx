/**
 * Tests of the app's language: French by default, and the athlete's choice kept in the
 * browser, against a simulated API answering with the contract's records.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import { LANGUAGE_STORAGE_KEY } from "./language";

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

describe("LanguageSwitch", () => {
  it("opens the app in French when the athlete never chose a language", async () => {
    localStorage.removeItem(LANGUAGE_STORAGE_KEY);

    openDaily();

    const nav = await screen.findByRole("navigation", { name: "Écrans" });
    expect(within(nav).getByRole("link", { name: "Aujourd'hui" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Langue" })).toHaveValue("fr");
    expect(document.documentElement.lang).toBe("fr");
  });

  it("opens the app in French when the browser keeps a language it does not know", async () => {
    localStorage.setItem(LANGUAGE_STORAGE_KEY, "de");

    openDaily();

    expect(await screen.findByRole("navigation", { name: "Écrans" })).toBeInTheDocument();
  });

  it("switches the app to English and keeps the choice", async () => {
    localStorage.removeItem(LANGUAGE_STORAGE_KEY);
    openDaily();

    fireEvent.change(await screen.findByRole("combobox", { name: "Langue" }), {
      target: { value: "en" },
    });

    const nav = await screen.findByRole("navigation", { name: "Screens" });
    expect(within(nav).getByRole("link", { name: "Profile" })).toBeInTheDocument();
    expect(localStorage.getItem(LANGUAGE_STORAGE_KEY)).toBe("en");
    expect(document.documentElement.lang).toBe("en");
  });
});
