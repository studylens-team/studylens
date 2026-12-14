import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ModulesProvider } from "../../components/modules";
import type { Module } from "../../types";

vi.mock("../../lib/api", async () => {
  const actual = await vi.importActual<typeof import("../../lib/api")>("../../lib/api");
  return {
    ...actual,
    api: {
      listModules: vi.fn(),
      getModule: vi.fn(),
      listModuleDocuments: vi.fn(),
      getModuleProgress: vi.fn(),
      getModuleXP: vi.fn(),
      listModuleExams: vi.fn(),
      listDSBlancs: vi.fn(),
      listModuleAttempts: vi.fn(),
      getActiveDSBlancSession: vi.fn(),
      getLatestDSBlancAttempt: vi.fn(),
      generateQuiz: vi.fn(),
      submitQuizAnswers: vi.fn(),
    },
  };
});

import { api } from "../../lib/api";
import ModuleWorkspace from "./ModuleWorkspace";

const mocked = vi.mocked(api, true);

const MODULE: Module = {
  id: 1,
  user_id: "u",
  title: "Thermodynamics",
  description: "Heat and entropy",
  professor_instructions: "",
  important_topics: "",
  excluded_topics: "",
  mastery_score: 0.4,
  created_at: "2026-01-01T00:00:00Z",
};

function renderWorkspace() {
  return render(
    <ModulesProvider>
      <ModuleWorkspace moduleId={1} />
    </ModulesProvider>,
  );
}

beforeEach(() => {
  vi.resetAllMocks();
  mocked.listModules.mockResolvedValue([MODULE]);
  mocked.getModule.mockResolvedValue(MODULE);
  mocked.listModuleDocuments.mockResolvedValue([
    { id: 1, module_id: 1, user_id: "u", filename: "course.pdf", file_size: 2048, status: "processed", created_at: "2026-01-01" },
  ]);
  mocked.getModuleProgress.mockResolvedValue({
    module_id: 1,
    quizzes: 0,
    attempts: 0,
    average_percentage: 0,
    best_percentage: 0,
    ds_blanc_exams: 0,
    ds_blanc_attempts: 0,
    average_ds_blanc_percentage: 0,
    best_ds_blanc_percentage: 0,
  });
  mocked.getModuleXP.mockResolvedValue({ module_id: 1, total_xp: 20, level: 1, badges: [], ds_blanc_xp: 0, first_ds_blanc_completed: false });
  mocked.listModuleExams.mockResolvedValue([]);
  mocked.listDSBlancs.mockResolvedValue([]);
  mocked.listModuleAttempts.mockResolvedValue([]);
  window.location.hash = "#/modules/1/materials";
});

describe("module workspace tabs", () => {
  it("reflects the route tab and updates the hash when another tab is chosen", async () => {
    renderWorkspace();

    expect(await screen.findByRole("heading", { name: "Thermodynamics" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Materials" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("course.pdf")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "DS Blanc" }));
    expect(window.location.hash).toBe("#/modules/1/exams");
    await waitFor(() => expect(screen.getByRole("tab", { name: "DS Blanc" })).toHaveAttribute("aria-selected", "true"));
    expect(await screen.findByText("No DS Blanc yet")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Overview" }));
    expect(window.location.hash).toBe("#/modules/1");
  });

  it("loads module data once and shares it between tabs", async () => {
    renderWorkspace();
    await screen.findByRole("heading", { name: "Thermodynamics" });
    fireEvent.click(screen.getByRole("tab", { name: "QCM" }));
    await waitFor(() => expect(screen.getByRole("tab", { name: "QCM" })).toHaveAttribute("aria-selected", "true"));
    expect(mocked.getModule).toHaveBeenCalledTimes(1);
    expect(mocked.listModuleDocuments).toHaveBeenCalledTimes(1);
  });
});

describe("QCM zero-answer confirmation", () => {
  it("asks before submitting without answers; blank answers remain valid", async () => {
    window.location.hash = "#/modules/1/qcm";
    mocked.generateQuiz.mockResolvedValue({
      mode: "generated",
      quiz_id: 9,
      questions: [{ question: "Q1?", options: ["A", "B"], source: null }],
      sources: [],
    });
    mocked.submitQuizAnswers.mockResolvedValue({
      mode: "generated",
      quiz_id: 9,
      score: 0,
      total: 1,
      percentage: 0,
      results: [],
      xp: 0,
      attempt_kind: "official",
    });
    renderWorkspace();

    fireEvent.click(await screen.findByRole("button", { name: /generate qcm/i }));
    fireEvent.click(await screen.findByRole("button", { name: "Submit Quiz" }));

    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText(/You haven't answered any question\. Submit anyway\? Blank answers score 0\./)).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(mocked.submitQuizAnswers).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Submit Quiz" }));
    fireEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Submit anyway" }));
    await waitFor(() => expect(mocked.submitQuizAnswers).toHaveBeenCalledTimes(1));
    expect(mocked.submitQuizAnswers).toHaveBeenCalledWith(1, 9, [{ question_index: 0, chosen_answer: "" }]);
    expect(await screen.findByText(/Score: 0 \/ 1/)).toBeInTheDocument();
  });

  it("does not ask when at least one question is answered", async () => {
    window.location.hash = "#/modules/1/qcm";
    mocked.generateQuiz.mockResolvedValue({
      mode: "generated",
      quiz_id: 9,
      questions: [{ question: "Q1?", options: ["A", "B"], source: null }],
      sources: [],
    });
    mocked.submitQuizAnswers.mockResolvedValue({
      mode: "generated", quiz_id: 9, score: 1, total: 1, percentage: 100, results: [], xp: 10, attempt_kind: "official",
    });
    renderWorkspace();
    fireEvent.click(await screen.findByRole("button", { name: /generate qcm/i }));
    fireEvent.click(await screen.findByLabelText("A"));
    fireEvent.click(screen.getByRole("button", { name: "Submit Quiz" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    await waitFor(() => expect(mocked.submitQuizAnswers).toHaveBeenCalledTimes(1));
  });
});
