import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { DSBlancAttemptResponse, DSBlancExamPublic, DSBlancSession } from "../../types";

vi.mock("../../lib/api", async () => {
  const actual = await vi.importActual<typeof import("../../lib/api")>("../../lib/api");
  return {
    ...actual,
    api: {
      getDSBlanc: vi.fn(),
      getActiveDSBlancSession: vi.fn(),
      getLatestDSBlancAttempt: vi.fn(),
      startDSBlancSession: vi.fn(),
      submitDSBlanc: vi.fn(),
    },
  };
});

import { ApiError, api } from "../../lib/api";
import ExamRoom from "./ExamRoom";

// RichText shows a plain fallback until its lazy markdown chunk loads, then swaps in the real element.
// An element found by findByText can be the fallback and be gone a moment later, so query fresh each try.
const expectRichText = (text: string) => waitFor(() => expect(screen.getByText(text)).toBeInTheDocument());

const mocked = vi.mocked(api, true);

const EXAM: DSBlancExamPublic = {
  exam_id: 7,
  module_id: 1,
  mode: "generated",
  title: "Thermo DS",
  duration_minutes: 10,
  difficulty: "medium",
  instructions: "Read carefully",
  questions: [
    { exercise_index: 0, question: "What is entropy?", answer_type: "open", options: [], points: 4, concepts: [], source: null },
    { exercise_index: 1, question: "Pick one", answer_type: "choice", options: ["Alpha", "Beta"], points: 2, concepts: [], source: null },
  ],
  sources: [],
  created_at: "2026-01-01",
};

function session(secondsRemaining: number, id = 55): DSBlancSession {
  return {
    session_id: id,
    exam_id: 7,
    started_at: "2026-01-01T10:00:00",
    deadline_at: "2026-01-01T10:10:00",
    grace_seconds: 120,
    server_now: "2026-01-01T10:00:00",
    seconds_remaining: secondsRemaining,
    submitted: false,
  };
}

const ATTEMPT: DSBlancAttemptResponse = {
  attempt_id: 1,
  exam_id: 7,
  status: "graded",
  score: 3,
  possible_points: 6,
  percentage: 50,
  manual_review_required: false,
  xp: 10,
  answers: [
    { exercise_index: 0, answer: "mine" },
    { exercise_index: 1, answer: "Alpha" },
  ],
  results: [
    {
      exercise_index: 0,
      status: "graded",
      earned_points: 3,
      possible_points: 4,
      correct_elements: [],
      missing_elements: [],
      explanation: "SECRET-EXPLANATION",
      expected_answer: "SECRET-EXPECTED",
      rubric: [{ criterion: "SECRET-RUBRIC", points: 4 }],
      source: null,
      weak_concepts: [],
      recommended_activities: [],
    },
  ],
  submitted_at: "2026-01-01",
  attempt_kind: "official",
};

const SECRETS = ["SECRET-EXPECTED", "SECRET-EXPLANATION", "SECRET-RUBRIC"];

function noAttempt() {
  mocked.getLatestDSBlancAttempt.mockResolvedValue(null);
}

function renderRoom() {
  return render(<ExamRoom moduleId={1} examId={7} />);
}

beforeEach(() => {
  vi.resetAllMocks();
  window.localStorage.clear();
  mocked.getDSBlanc.mockResolvedValue(EXAM);
  mocked.getActiveDSBlancSession.mockResolvedValue({ session: null });
  noAttempt();
});

afterEach(() => {
  vi.useRealTimers();
});

/** Flush pending promise callbacks while fake timers are active. */
async function flush() {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(0);
  });
}

async function tick(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

describe("correction gate", () => {
  it("never renders corrections before a successful submit, then shows them after", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(600) });
    mocked.submitDSBlanc.mockResolvedValue(ATTEMPT);
    const { container } = renderRoom();

    const textarea = await screen.findByLabelText("Your answer");
    fireEvent.change(textarea, { target: { value: "mine" } });
    for (const secret of SECRETS) expect(container.textContent).not.toContain(secret);

    fireEvent.click(screen.getByRole("button", { name: /review & submit/i }));
    await screen.findByText("Review before submission");
    for (const secret of SECRETS) expect(container.textContent).not.toContain(secret);

    fireEvent.click(screen.getByRole("button", { name: /submit complete exam/i }));
    await expectRichText("SECRET-EXPECTED");
    expect(screen.getByText("SECRET-EXPLANATION")).toBeInTheDocument();
    expect(screen.getByText("Official")).toBeInTheDocument();
    expect(screen.getByText(/official attempt and counts toward mastery/i)).toBeInTheDocument();
  });

  it("does not render a previous attempt's corrections on the ready stage", async () => {
    mocked.getLatestDSBlancAttempt.mockResolvedValue(ATTEMPT);
    const { container } = renderRoom();
    await screen.findByRole("button", { name: /start practice retake/i });
    expect(screen.getByText(/practice retake: it is corrected for learning but does not count/i)).toBeInTheDocument();
    for (const secret of SECRETS) expect(container.textContent).not.toContain(secret);
  });
});

describe("server-authoritative timer", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  it("starts from seconds_remaining, counts down, resyncs after a tab gap and warns by colour", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(600) });
    renderRoom();
    await flush();

    const timer = screen.getByRole("timer");
    expect(timer).toHaveTextContent("10:00");
    await tick(3000);
    expect(timer).toHaveTextContent("09:57");

    // The tab sleeps for 30s: the wall clock moves but no interval fires.
    vi.setSystemTime(Date.now() + 30_000);
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(500) });
    Object.defineProperty(document, "visibilityState", { value: "visible", configurable: true });
    await act(async () => {
      document.dispatchEvent(new Event("visibilitychange"));
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(screen.getByRole("timer")).toHaveTextContent("08:20");
    expect(mocked.getActiveDSBlancSession).toHaveBeenCalledTimes(2);

    // Under five minutes the chip turns amber.
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(200) });
    await act(async () => {
      document.dispatchEvent(new Event("visibilitychange"));
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(screen.getByRole("timer").className).toMatch(/warning/);
    expect(screen.getByTestId("timer-announcement")).toHaveTextContent("5 minutes remaining");
  });

  it("auto-submits exactly once when the clock reaches zero", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(3) });
    mocked.submitDSBlanc.mockReturnValue(new Promise(() => undefined));
    renderRoom();
    await flush();
    fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: "partial" } });

    await tick(2000);
    expect(mocked.submitDSBlanc).not.toHaveBeenCalled();
    await tick(1000);
    expect(mocked.submitDSBlanc).toHaveBeenCalledTimes(1);
    expect(mocked.submitDSBlanc).toHaveBeenCalledWith(1, 7, [
      { exercise_index: 0, answer: "partial" },
      { exercise_index: 1, answer: "" },
    ]);
    await tick(5000);
    expect(mocked.submitDSBlanc).toHaveBeenCalledTimes(1);
  });
});

describe("double submit", () => {
  it("calls submitDSBlanc once when two clicks land before React re-renders", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(600) });
    mocked.submitDSBlanc.mockReturnValue(new Promise(() => undefined));
    renderRoom();

    fireEvent.change(await screen.findByLabelText("Your answer"), { target: { value: "x" } });
    fireEvent.click(screen.getByRole("button", { name: /review & submit/i }));
    const submit = await screen.findByRole("button", { name: /submit complete exam/i });
    // Both clicks run inside one batch, so the button is still mounted for the second one:
    // only the submit lock can stop the duplicate request.
    act(() => {
      submit.click();
      submit.click();
    });
    expect(mocked.submitDSBlanc).toHaveBeenCalledTimes(1);
  });

  it("auto-submits once under StrictMode's double-invoked effects", async () => {
    vi.useFakeTimers();
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(2) });
    mocked.submitDSBlanc.mockReturnValue(new Promise(() => undefined));
    render(
      <StrictMode>
        <ExamRoom moduleId={1} examId={7} />
      </StrictMode>,
    );
    await flush();
    await tick(3000);
    await tick(5000);
    expect(mocked.submitDSBlanc).toHaveBeenCalledTimes(1);
    expect(mocked.startDSBlancSession).not.toHaveBeenCalled();
  });
});

describe("tab gaps and stale responses", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    Object.defineProperty(document, "visibilityState", { value: "visible", configurable: true });
  });

  it("auto-submits once with the restored draft when the sitting expired while the page was closed", async () => {
    window.localStorage.setItem("studyforge:ds-draft:7:55", JSON.stringify({ 0: "written before closing" }));
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(0) });
    mocked.submitDSBlanc.mockReturnValue(new Promise(() => undefined));
    renderRoom();
    await flush();
    await tick(2000);
    expect(mocked.submitDSBlanc).toHaveBeenCalledTimes(1);
    expect(mocked.submitDSBlanc).toHaveBeenCalledWith(1, 7, [
      { exercise_index: 0, answer: "written before closing" },
      { exercise_index: 1, answer: "" },
    ]);
  });

  it("auto-submits once when the tab was hidden past the deadline", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(600) });
    mocked.submitDSBlanc.mockReturnValue(new Promise(() => undefined));
    renderRoom();
    await flush();
    expect(mocked.submitDSBlanc).not.toHaveBeenCalled();

    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(0) });
    await act(async () => {
      document.dispatchEvent(new Event("visibilitychange"));
      await vi.advanceTimersByTimeAsync(0);
    });
    await tick(3000);
    expect(mocked.submitDSBlanc).toHaveBeenCalledTimes(1);
  });

  it("ignores an older resync response that arrives after a newer one", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(600) });
    renderRoom();
    await flush();

    let resolveSlow: (value: { session: DSBlancSession }) => void = () => undefined;
    mocked.getActiveDSBlancSession.mockReturnValueOnce(new Promise((resolve) => (resolveSlow = resolve)));
    mocked.getActiveDSBlancSession.mockResolvedValueOnce({ session: session(300) });
    await act(async () => {
      document.dispatchEvent(new Event("visibilitychange"));
      document.dispatchEvent(new Event("visibilitychange"));
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(screen.getByRole("timer")).toHaveTextContent("05:00");

    await act(async () => {
      resolveSlow({ session: session(590) });
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(screen.getByRole("timer")).toHaveTextContent("05:00");
  });

  it("opens on the ready stage with a warning when the in-progress check fails", async () => {
    vi.useRealTimers();
    mocked.getActiveDSBlancSession.mockRejectedValue(new Error("network down"));
    renderRoom();
    expect(await screen.findByRole("button", { name: /start examination/i })).toBeInTheDocument();
    expect(screen.getByText(/could not check for an in-progress sitting/i)).toBeInTheDocument();
  });
});

describe("open and restore", () => {
  it("goes straight to the taking stage with the restored timer and draft", async () => {
    window.localStorage.setItem("studyforge:ds-draft:7:55", JSON.stringify({ 0: "my saved draft" }));
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(420) });
    renderRoom();

    expect(await screen.findByLabelText("Your answer")).toHaveValue("my saved draft");
    expect(screen.getByRole("timer")).toHaveTextContent(/0[67]:\d\d/);
    expect(screen.getByText("Restored your in-progress attempt.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /start examination/i })).toBeNull();
    expect(mocked.startDSBlancSession).not.toHaveBeenCalled();
  });

  it("saves drafts to localStorage as the student types", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(600) });
    renderRoom();
    fireEvent.change(await screen.findByLabelText("Your answer"), { target: { value: "typed" } });
    await waitFor(() => expect(window.localStorage.getItem("studyforge:ds-draft:7:55")).toBe(JSON.stringify({ 0: "typed" })));
  });

  it("saves the last keystrokes when the room unmounts before the debounce fires", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(600) });
    const { unmount } = renderRoom();
    fireEvent.change(await screen.findByLabelText("Your answer"), { target: { value: "last words" } });
    unmount();
    expect(window.localStorage.getItem("studyforge:ds-draft:7:55")).toBe(JSON.stringify({ 0: "last words" }));
  });

  it("shows the ready stage when there is no active session", async () => {
    renderRoom();
    expect(await screen.findByRole("button", { name: /start examination/i })).toBeEnabled();
    expect(screen.getByText("10 min")).toBeInTheDocument();
    expect(screen.getByText("2 exercises")).toBeInTheDocument();
    expect(screen.queryByRole("timer")).toBeNull();
  });

  it("disables Start while the request is pending and starts only one session", async () => {
    let resolve: (value: DSBlancSession) => void = () => undefined;
    mocked.startDSBlancSession.mockReturnValue(new Promise<DSBlancSession>((r) => (resolve = r)));
    renderRoom();

    const start = await screen.findByRole("button", { name: /start examination/i });
    fireEvent.click(start);
    fireEvent.click(start);
    expect(start).toBeDisabled();
    expect(mocked.startDSBlancSession).toHaveBeenCalledTimes(1);

    await act(async () => resolve(session(600)));
    expect(await screen.findByRole("timer")).toHaveTextContent(/(10:00|09:5\d)/);
  });
});

describe("blank confirmation", () => {
  it("asks before submitting an all-blank exam; cancel keeps the exam, confirm submits blanks", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(600) });
    mocked.submitDSBlanc.mockResolvedValue(ATTEMPT);
    renderRoom();

    await screen.findByLabelText("Your answer");
    fireEvent.click(screen.getByRole("button", { name: /review & submit/i }));
    fireEvent.click(await screen.findByRole("button", { name: /submit complete exam/i }));

    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText(/All answers are blank\. Submit anyway\? Blank answers score 0\./)).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(mocked.submitDSBlanc).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: /submit complete exam/i }));
    fireEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Submit anyway" }));
    await waitFor(() => expect(mocked.submitDSBlanc).toHaveBeenCalledTimes(1));
    expect(mocked.submitDSBlanc).toHaveBeenCalledWith(1, 7, [
      { exercise_index: 0, answer: "" },
      { exercise_index: 1, answer: "" },
    ]);
  });

  it("notes the blank count in review without a dialog when some answers exist", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(600) });
    mocked.submitDSBlanc.mockResolvedValue(ATTEMPT);
    renderRoom();
    fireEvent.change(await screen.findByLabelText("Your answer"), { target: { value: "a" } });
    fireEvent.click(screen.getByRole("button", { name: /review & submit/i }));
    expect(await screen.findByText(/1 exercise is blank/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /submit complete exam/i }));
    expect(screen.queryByRole("dialog")).toBeNull();
    await waitFor(() => expect(mocked.submitDSBlanc).toHaveBeenCalledTimes(1));
  });
});

describe("submission failures", () => {
  it("keeps the draft and offers a retry after a network failure", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(600) });
    mocked.submitDSBlanc.mockRejectedValueOnce(new Error("Cannot reach the StudyForge backend.")).mockResolvedValueOnce(ATTEMPT);
    renderRoom();
    fireEvent.change(await screen.findByLabelText("Your answer"), { target: { value: "keep me" } });
    fireEvent.click(screen.getByRole("button", { name: /review & submit/i }));
    fireEvent.click(screen.getByRole("button", { name: /submit complete exam/i }));

    expect(await screen.findByText(/Cannot reach the StudyForge backend/)).toBeInTheDocument();
    expect(window.localStorage.getItem("studyforge:ds-draft:7:55")).toBe(JSON.stringify({ 0: "keep me" }));
    fireEvent.click(screen.getByRole("button", { name: /retry submit/i }));
    await expectRichText("SECRET-EXPECTED");
    expect(window.localStorage.getItem("studyforge:ds-draft:7:55")).toBeNull();
  });

  it("loads the latest attempt when the server says it was already submitted", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(600) });
    mocked.submitDSBlanc.mockRejectedValue(new ApiError(409, "This DS Blanc session was already submitted."));
    mocked.getLatestDSBlancAttempt.mockResolvedValue(ATTEMPT);
    renderRoom();
    await screen.findByLabelText("Your answer");
    fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: "x" } });
    fireEvent.click(screen.getByRole("button", { name: /review & submit/i }));
    fireEvent.click(screen.getByRole("button", { name: /submit complete exam/i }));
    await expectRichText("SECRET-EXPECTED");
  });

  it("offers a restart when the exam was never started", async () => {
    mocked.getActiveDSBlancSession.mockResolvedValue({ session: session(600) });
    mocked.submitDSBlanc.mockRejectedValue(new ApiError(409, "Start this DS Blanc before submitting it."));
    mocked.startDSBlancSession.mockResolvedValue(session(500, 56));
    renderRoom();
    fireEvent.change(await screen.findByLabelText("Your answer"), { target: { value: "keep" } });
    fireEvent.click(screen.getByRole("button", { name: /review & submit/i }));
    fireEvent.click(screen.getByRole("button", { name: /submit complete exam/i }));
    fireEvent.click(await screen.findByRole("button", { name: /start this ds blanc again/i }));
    await waitFor(() => expect(mocked.startDSBlancSession).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(window.localStorage.getItem("studyforge:ds-draft:7:56")).toBe(JSON.stringify({ 0: "keep" })));
    expect(window.localStorage.getItem("studyforge:ds-draft:7:55")).toBeNull();
  });
});
