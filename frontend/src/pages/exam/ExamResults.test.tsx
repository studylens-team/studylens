import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { DSBlancAttemptResponse, DSBlancExamPublic } from "../../types";
import ExamResults from "./ExamResults";

// RichText shows a plain fallback until its lazy markdown chunk loads, then swaps in the real element.
// An element found by findByText can be the fallback and be gone a moment later, so query fresh each try.
const expectRichText = (text: string) => waitFor(() => expect(screen.getByText(text)).toBeInTheDocument());

const exam: DSBlancExamPublic = {
  exam_id: 1,
  module_id: 1,
  mode: "generated",
  title: "Exam One",
  duration_minutes: 60,
  difficulty: "medium",
  instructions: "Read carefully",
  questions: [{ exercise_index: 0, question: "What is entropy?", answer_type: "open", options: [], points: 4, concepts: [], source: null }],
  sources: [],
  created_at: "2026-01-01",
};

const attempt: DSBlancAttemptResponse = {
  attempt_id: 1,
  exam_id: 1,
  status: "graded",
  score: 3,
  possible_points: 4,
  percentage: 75,
  manual_review_required: false,
  xp: 10,
  answers: [{ exercise_index: 0, answer: "mine" }],
  results: [
    {
      exercise_index: 0,
      status: "graded",
      earned_points: 3,
      possible_points: 4,
      correct_elements: ["CORRECT-ELEM"],
      missing_elements: ["MISSING-ELEM"],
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

describe("ExamResults", () => {
  it("shows score, badge, counting note and corrections", async () => {
    render(<ExamResults exam={exam} attempt={attempt} />);
    await expectRichText("SECRET-EXPECTED");
    await expectRichText("SECRET-EXPLANATION");
    await expectRichText("SECRET-RUBRIC");
    await expectRichText("CORRECT-ELEM");
    expect(screen.getByText("Official")).toBeInTheDocument();
    expect(screen.getByText(/Final score: 3 \/ 4 points \(75%\)/)).toBeInTheDocument();
    expect(screen.getByText(/official attempt and counts toward mastery/i)).toBeInTheDocument();
  });

  it("labels late attempts as feedback only", () => {
    render(<ExamResults exam={exam} attempt={{ ...attempt, attempt_kind: "late" }} />);
    expect(screen.getByText("Late")).toBeInTheDocument();
    expect(screen.getByText(/does not count toward mastery or XP/i)).toBeInTheDocument();
  });

  it("does not invent a score when manual review is pending", () => {
    render(<ExamResults exam={exam} attempt={{ ...attempt, manual_review_required: true, score: null, percentage: null }} />);
    expect(screen.getByText("Pending review")).toBeInTheDocument();
    expect(screen.queryByText(/Final score/)).toBeNull();
  });

  it("describes legacy attempts with unknown provenance from the server's counting flag", () => {
    const { unmount } = render(
      <ExamResults exam={exam} attempt={{ ...attempt, attempt_kind: null, counts_toward_progress: true }} />,
    );
    expect(screen.getByText(/no provenance was recorded.*counts toward mastery\./i)).toBeInTheDocument();
    unmount();
    render(<ExamResults exam={exam} attempt={{ ...attempt, attempt_kind: null, counts_toward_progress: false }} />);
    expect(screen.getByText(/no provenance was recorded.*does not count/i)).toBeInTheDocument();
  });

  it("explains demo content", () => {
    render(<ExamResults exam={{ ...exam, mode: "demo" }} attempt={{ ...attempt, attempt_kind: "demo" }} />);
    expect(screen.getByText(/No mastery or XP was awarded/i)).toBeInTheDocument();
  });
});
