import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ModulesProvider } from "../components/modules";
import Dashboard from "./Dashboard";
import type { DashboardResponse, Module } from "../types";

vi.mock("../lib/api", () => ({
  USER_ID: "s1",
  api: {
    listModules: vi.fn(),
    createModule: vi.fn(),
    getDashboard: vi.fn(),
    getModuleXP: vi.fn(),
    getModuleProgress: vi.fn(),
    listModuleExams: vi.fn(),
    listModuleAttempts: vi.fn(),
  },
}));

import { api } from "../lib/api";

const mocked = vi.mocked(api, true);

function makeModule(id: number, title: string, mastery: number): Module {
  return {
    id,
    user_id: "u",
    title,
    description: `${title} description`,
    professor_instructions: "",
    important_topics: "",
    excluded_topics: "",
    mastery_score: mastery,
    created_at: "2026-01-01T00:00:00Z",
  };
}

function localDatePlus(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function dashboardPayload(): DashboardResponse {
  const modules = [makeModule(1, "Algorithms", 0.5), makeModule(2, "Networks", 0.7)];
  return {
    today: localDatePlus(0),
    modules: modules.map((module) => ({
      module,
      xp: { module_id: module.id, total_xp: 60, level: 2, badges: [], ds_blanc_xp: 0, first_ds_blanc_completed: false },
      progress: {
        module_id: module.id,
        quizzes: 2,
        attempts: 2,
        average_percentage: 70,
        best_percentage: 80,
        ds_blanc_exams: 0,
        ds_blanc_attempts: 0,
        average_ds_blanc_percentage: 0,
        best_ds_blanc_percentage: 0,
      },
      exams:
        module.id === 1
          ? [{ id: 9, module_id: 1, user_id: "u", title: "Final exam", exam_date: localDatePlus(12), notes: "", created_at: "" }]
          : [],
      attempts:
        module.id === 1
          ? [
              {
                id: 1,
                quiz_id: 1,
                module_id: 1,
                user_id: "u",
                score: 4,
                total: 5,
                percentage: 80,
                answers: [],
                created_at: new Date().toISOString(),
                xp: 10,
                attempt_kind: "practice" as const,
              },
            ]
          : [],
    })),
    recent_activity: [
      {
        kind: "ds_blanc",
        module_id: 1,
        module_title: "Algorithms",
        title: "Sample DS",
        score: 6,
        possible: 10,
        percentage: 60,
        attempt_kind: "demo",
        submitted_at: new Date().toISOString(),
      },
      {
        kind: "quiz",
        module_id: 1,
        module_title: "Algorithms",
        title: "QCM quiz",
        score: 4,
        possible: 5,
        percentage: 80,
        attempt_kind: "practice",
        submitted_at: new Date().toISOString(),
      },
    ],
    today_plan: [
      {
        topic: "Graph traversal",
        hours: 1,
        date: localDatePlus(0),
        activity: "practice",
        reason: "Weak topic you listed",
        module_id: 1,
        module_title: "Algorithms",
        exam_title: "Final exam",
        exam_date: localDatePlus(12),
        days_left: 12,
      },
    ],
  };
}

beforeEach(() => {
  vi.resetAllMocks();
  mocked.listModules.mockResolvedValue([makeModule(1, "Algorithms", 0.5), makeModule(2, "Networks", 0.7)]);
  mocked.getDashboard.mockResolvedValue(dashboardPayload());
});

function renderDashboard() {
  return render(
    <ModulesProvider>
      <Dashboard />
    </ModulesProvider>,
  );
}

describe("Dashboard", () => {
  it("renders the stat row, module cards and exam countdown", async () => {
    renderDashboard();

    expect(await screen.findByText("Algorithms")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Networks" })).toBeInTheDocument();

    const modulesStat = screen.getByText("Modules", { selector: "dt" }).closest("div")!;
    expect(within(modulesStat).getByText("2")).toBeInTheDocument();

    const mastery = screen.getByText("Maîtrise moyenne").closest("div")!;
    expect(within(mastery).getByText("60%")).toBeInTheDocument();

    await waitFor(() => expect(screen.getByText("Niveau 3")).toBeInTheDocument()); // 120 XP total
    expect(screen.getByText("dans 12 jours")).toBeInTheDocument();
    expect(screen.getByText("Final exam")).toBeInTheDocument();
    expect(screen.getByText("Practice")).toBeInTheDocument();

    const card = screen.getByRole("heading", { name: "Algorithms" }).closest("a");
    expect(card).toHaveAttribute("href", "#/modules/1");
  });

  it("loads all statistics with exactly one dashboard request", async () => {
    renderDashboard();
    await screen.findByText("Final exam");
    expect(mocked.getDashboard).toHaveBeenCalledTimes(1);
    expect(mocked.getDashboard).toHaveBeenCalledWith(localDatePlus(0));
    expect(mocked.getModuleXP).not.toHaveBeenCalled();
    expect(mocked.getModuleProgress).not.toHaveBeenCalled();
    expect(mocked.listModuleExams).not.toHaveBeenCalled();
    expect(mocked.listModuleAttempts).not.toHaveBeenCalled();
  });

  it("renders today's study plan and demo-labelled recent activity", async () => {
    renderDashboard();
    const link = (await screen.findByText(/S'entraîner: Graph traversal/)).closest("a")!;
    expect(link).toHaveAttribute("href", "#/modules/1/qcm");
    expect(within(link).getByText(/Weak topic you listed/)).toBeInTheDocument();
    expect(within(link).getByText("1 h")).toBeInTheDocument();

    expect(screen.getByText("Demo")).toBeInTheDocument();
    expect(screen.getByText(/DS Blanc/)).toBeInTheDocument();
    expect(screen.getByText("6/10 (60%)", { exact: false })).toBeInTheDocument();
  });

  it("shows an empty state when no session is planned today", async () => {
    mocked.getDashboard.mockResolvedValue({ ...dashboardPayload(), today_plan: [] });
    renderDashboard();
    expect(await screen.findByText("Aucune séance prévue aujourd'hui")).toBeInTheDocument();
    // The fixture has an upcoming exam, so the hint must not ask for an exam date.
    expect(screen.queryByText(/Donne une date d'examen au tuteur/i)).toBeNull();
    expect(screen.getByText(/Rien de prévu aujourd'hui/i)).toBeInTheDocument();
  });

  it("labels recent activity with unknown provenance as Unknown, never Practice", async () => {
    const payload = dashboardPayload();
    payload.recent_activity = [{ ...payload.recent_activity[1], attempt_kind: null }];
    mocked.getDashboard.mockResolvedValue(payload);
    renderDashboard();
    expect(await screen.findByText("Unknown")).toBeInTheDocument();
    expect(screen.queryByText("Practice")).toBeNull();
  });

  it("does not count demo attempts in the streak", async () => {
    const payload = dashboardPayload();
    payload.modules[0].attempts[0].attempt_kind = "demo";
    mocked.getDashboard.mockResolvedValue(payload);
    renderDashboard();
    await screen.findByText("Final exam");
    const streak = screen.getByText("Série de jours", { selector: "dt" }).closest("div")!;
    expect(within(streak).getByText("0")).toBeInTheDocument();
    expect(within(streak).getByText("jour")).toBeInTheDocument(); // French: "0 jour", singular
  });

  it("opens the New module dialog and creates a module", async () => {
    const user = userEvent.setup();
    mocked.createModule.mockResolvedValue(makeModule(3, "Databases", 0));
    renderDashboard();
    await screen.findByRole("heading", { name: "Algorithms" });

    await user.click(screen.getByRole("button", { name: "Nouveau module" }));
    const dialog = screen.getByRole("dialog", { name: "New module" });
    expect(dialog).toBeInTheDocument();

    const submit = within(dialog).getByRole("button", { name: "Create module" });
    expect(submit).toBeDisabled();

    await user.type(within(dialog).getByLabelText(/Title/), "Databases");
    await user.click(submit);

    await waitFor(() => expect(mocked.createModule).toHaveBeenCalledTimes(1));
    expect(mocked.createModule).toHaveBeenCalledWith(
      expect.objectContaining({ title: "Databases", description: "" }),
    );
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(await screen.findByRole("heading", { name: "Databases" })).toBeInTheDocument();
  });

  it("shows an error alert instead of zeros when the dashboard request fails", async () => {
    mocked.getDashboard.mockRejectedValue(new Error("boom"));
    renderDashboard();
    await screen.findByRole("heading", { name: "Algorithms" });
    expect(await screen.findByText(/Statistics could not be loaded: boom/)).toBeInTheDocument();
    expect(screen.getAllByText("Statistiques indisponibles").length).toBeGreaterThan(0);
    expect(screen.getByText("XP en partie indisponible")).toBeInTheDocument();
    expect(screen.getByText("Planning indisponible")).toBeInTheDocument();
  });

  it("shows a retry action when modules fail to load", async () => {
    mocked.listModules.mockRejectedValueOnce(new Error("offline"));
    renderDashboard();
    expect(await screen.findByText("offline")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Réessayer" }));
    expect(await screen.findByRole("heading", { name: "Algorithms" })).toBeInTheDocument();
  });
});
