/**
 * The coach's tabs of the daily view, as the tests open them.
 */
import { fireEvent, screen } from "@testing-library/react";

/**
 * Show one tab of the coach's side, whose panel the others hide.
 *
 * @param name - The tab's name, a pattern for the memory's, which carries a count.
 */
export async function showTab(name: string | RegExp): Promise<void> {
  fireEvent.click(await screen.findByRole("tab", { name }));
}
