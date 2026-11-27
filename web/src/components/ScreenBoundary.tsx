/**
 * Keeps a screen that fails while it is shown from taking the whole app down: the header
 * and the way to other screens stay.
 */
import { Component, type ReactNode } from "react";

import { ProblemMessage } from "./ProblemMessage";

/** What the boundary wraps. */
interface ScreenBoundaryProps {
  /** The screen. */
  readonly children: ReactNode;
  /** Forgets what the screen read, so that opening it again reads the API afresh. */
  readonly onFailure?: () => void;
  /** Changes on each visit of an address; a failed screen starts afresh when it does. */
  readonly visit?: string;
}

/** Whether the screen failed, and with what. */
interface ScreenBoundaryState {
  /** What the screen failed with; `undefined` while it works. */
  readonly failure: unknown;
  /** Whether the screen failed. */
  readonly hasFailed: boolean;
}

/**
 * Show a screen, or a part of one such as a chat exchange, or why it failed. Give it a `key` per address, so another screen
 * starts afresh, and its `visit` per visit, so a failed screen starts afresh when a link
 * is followed again.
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
   * Start afresh when the screen failed and the athlete follows a link again, even to
   * the same screen; a screen that works keeps its state.
   *
   * @param previous - The properties before this update.
   */
  override componentDidUpdate(previous: ScreenBoundaryProps): void {
    const isNewVisit = previous.visit !== this.props.visit;
    if (isNewVisit && this.state.hasFailed) {
      this.setState({ failure: undefined, hasFailed: false });
    }
  }

  /**
   * Forget what the screen read; React itself writes the failure to the console.
   */
  override componentDidCatch(): void {
    this.props.onFailure?.();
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
