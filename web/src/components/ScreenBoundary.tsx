/**
 * Keeps a screen that fails while it is shown from taking the whole app down: the header
 * and the way to other screens stay.
 */
import { Component, type ErrorInfo, type ReactNode } from "react";

import { ProblemMessage } from "./ProblemMessage";

/** What the boundary wraps. */
interface ScreenBoundaryProps {
  /** The screen. */
  readonly children: ReactNode;
  /** Forgets what the screen read, so that opening it again reads the API afresh. */
  readonly onFailure: () => void;
}

/** Whether the screen failed, and with what. */
interface ScreenBoundaryState {
  /** What the screen failed with; `undefined` while it works. */
  readonly failure: unknown;
  /** Whether the screen failed. */
  readonly hasFailed: boolean;
}

/**
 * Show a screen, or why it failed. Give it a `key` per visit of an address, so that
 * following a link, even to the same screen, starts afresh.
 */
export class ScreenBoundary extends Component<ScreenBoundaryProps, ScreenBoundaryState> {
  override state: ScreenBoundaryState = { failure: undefined, hasFailed: false };

  /**
   * Remember what the screen failed with.
   *
   * @param failure - What it threw.
   * @returns The new state.
   */
  static getDerivedStateFromError(failure: unknown): ScreenBoundaryState {
    return { failure, hasFailed: true };
  }

  /**
   * Keep the failure in the browser's console for the developer.
   *
   * @param failure - What the screen threw.
   * @param info - Where in the screen.
   */
  override componentDidCatch(failure: unknown, info: ErrorInfo): void {
    console.error(failure, info.componentStack);
    this.props.onFailure();
  }

  /**
   * Show the screen, or why it failed.
   *
   * @returns The screen or the message.
   */
  override render(): ReactNode {
    return this.state.hasFailed ? (
      <ProblemMessage error={this.state.failure} />
    ) : (
      this.props.children
    );
  }
}
