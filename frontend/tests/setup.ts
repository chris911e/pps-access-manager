import { cleanup } from "@testing-library/preact";
import { afterEach, beforeEach, vi } from "vitest";

// jsdom does not implement modal dialogs.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true;
};

// Leaving the page is not possible in jsdom, so tests check where it would go.
vi.mock("../src/navigation", () => ({ goTo: vi.fn() }));

beforeEach(() => window.history.replaceState(null, "", "/"));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});
