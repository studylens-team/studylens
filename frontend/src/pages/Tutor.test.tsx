import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import Tutor from "./Tutor";

vi.mock("../lib/platform", () => ({
  getOverview: vi.fn(() => Promise.resolve({ language: "en" })),
  talk: vi.fn(),
  uploadCourse: vi.fn(),
}));

import { talk } from "../lib/platform";

class FakeRecognition {
  static last: FakeRecognition | null = null;
  lang = "";
  interimResults = false;
  continuous = false;
  onresult: ((e: unknown) => void) | null = null;
  onend: (() => void) | null = null;
  onerror: ((e: unknown) => void) | null = null;
  start = vi.fn();
  stop = vi.fn();
  abort = vi.fn();
  constructor() {
    FakeRecognition.last = this;
  }
}

const cancel = vi.fn();

beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn();
  (window as unknown as Record<string, unknown>).SpeechRecognition = FakeRecognition;
  Object.defineProperty(window, "speechSynthesis", { configurable: true, value: { cancel, getVoices: () => [], speak: vi.fn() } });
});

afterEach(() => {
  delete (window as unknown as Record<string, unknown>).SpeechRecognition;
  FakeRecognition.last = null;
  vi.clearAllMocks();
});

describe("tutor voice", () => {
  it("stops the microphone and sends nothing when the student leaves mid-question", async () => {
    const { unmount } = render(<Tutor />);
    await userEvent.click(await screen.findByRole("button", { name: "Talk to the tutor" }));
    const rec = FakeRecognition.last!;
    expect(rec.start).toHaveBeenCalled();
    const onend = rec.onend;

    unmount();

    expect(rec.abort).toHaveBeenCalled();
    expect(rec.onend).toBeNull();
    expect(cancel).toHaveBeenCalled();
    expect(onend).not.toBeNull();
    expect(talk).not.toHaveBeenCalled();
  });

  it("goes quiet at once when the voice is muted", async () => {
    render(<Tutor />);
    await waitFor(() => expect(screen.getByRole("button", { name: "Mute the tutor's voice" })).toBeTruthy());
    cancel.mockClear();
    await userEvent.click(screen.getByRole("button", { name: "Mute the tutor's voice" }));
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Turn on the tutor's voice" })).toBeTruthy();
  });
});

describe("next exam date", () => {
  it("shows the exam's own calendar day west of UTC", async () => {
    const env = (globalThis as unknown as { process: { env: Record<string, string | undefined> } }).process.env;
    const tz = env.TZ;
    env.TZ = "America/New_York"; // west of UTC, where "2026-12-20" read as UTC midnight is the 19th
    try {
      const { getOverview } = await import("../lib/platform");
      vi.mocked(getOverview).mockResolvedValueOnce({
        language: "en",
        exams: [{ title: "Calculus exam", date: "2026-12-20", days: 3 }],
      } as never);
      render(<Tutor />);
      expect(await screen.findByText("Sunday, December 20")).toBeTruthy();
      expect(screen.queryByText("Saturday, December 19")).toBeNull();
    } finally {
      env.TZ = tz;
    }
  });
});

describe("dock on a short screen", () => {
  it("follows the welcome text until the chat starts, then sticks to the bottom", async () => {
    vi.mocked(talk).mockResolvedValueOnce({ reply: "Hi! What are we working on?" } as never);
    render(<Tutor />);
    const dock = await screen.findByTestId("tutor-dock");
    // Sticky over the welcome text, the suggestions covered the headline on a phone.
    expect(dock.className).not.toContain("sticky");

    await userEvent.click(screen.getByRole("button", { name: "Hello!" }));
    await screen.findByText("Hi! What are we working on?");
    expect(screen.getByTestId("tutor-dock").className).toContain("sticky");
  });
});
