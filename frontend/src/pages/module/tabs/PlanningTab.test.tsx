import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { StudyPlan } from "../../../types";
import { StudyPlanView } from "./PlanningTab";

const PLAN: StudyPlan = {
  module_id: 1,
  exam_date: "2026-12-23",
  days_until_exam: 12,
  total_hours: 5,
  sessions: [
    { topic: "Entropy", hours: 1, date: "2026-12-11", activity: "learn", reason: "Weak topic you listed" },
    { topic: "Carnot cycle", hours: 1, date: "2026-12-11", activity: "learn", reason: "Core module topic" },
    { topic: "Entropy", hours: 1, date: "2026-12-12", activity: "practice", reason: "Weak topic you listed" },
    { topic: "Full DS Blanc rehearsal", hours: 2, date: "2026-12-22", activity: "mock_exam", reason: "Exam rehearsal" },
  ],
  topics: [
    { topic: "Entropy", hours: 2, sessions: 2, source: "listed" },
    { topic: "Carnot cycle", hours: 1, sessions: 1, source: "module" },
  ],
};

describe("StudyPlanView", () => {
  it("renders the summary, topic bars and a timeline grouped by date", () => {
    render(<StudyPlanView plan={PLAN} />);

    const summary = screen.getByText("Days until exam").closest("dl")!;
    expect(within(summary).getByText("12")).toBeInTheDocument();
    expect(within(summary).getByText("5 h")).toBeInTheDocument();
    expect(within(summary).getByText("4")).toBeInTheDocument();

    const bars = screen.getAllByTestId("topic-bar");
    expect(bars).toHaveLength(2);
    expect(bars[0]).toHaveStyle({ width: "100%" });
    expect(bars[1]).toHaveStyle({ width: "50%" });
    expect(screen.getByText("Choisi par toi")).toBeInTheDocument();
    expect(screen.getByText("Notion du module")).toBeInTheDocument();

    const timeline = screen.getByRole("heading", { name: "Timeline" }).closest("section")!;
    expect(within(timeline).getAllByRole("heading", { level: 4 })).toHaveLength(3);
    expect(within(timeline).getByText("Exam rehearsal")).toBeInTheDocument();
    expect(within(timeline).getAllByText("Weak topic you listed")).toHaveLength(2);
  });

  it("still renders legacy plans without dates or topics", () => {
    render(
      <StudyPlanView
        plan={{ module_id: 1, exam_date: "2026-12-23", total_hours: 1, sessions: [{ topic: "Old", hours: 1 }] }}
      />,
    );
    expect(screen.getByText(/Old/)).toBeInTheDocument();
    expect(screen.queryByText("Topic distribution")).not.toBeInTheDocument();
  });
});
