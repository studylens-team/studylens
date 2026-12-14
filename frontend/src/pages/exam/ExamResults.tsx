import RichText from "../../components/RichText";
import { Alert, AttemptBadge, Badge, Card } from "../../components/ui";
import { attemptCountingNote } from "../../lib/attempts";
import type { DSBlancAttemptResponse, DSBlancExamPublic } from "../../types";

/** Score, counting status and per-exercise corrections. Only ever rendered after a successful submit. */
export default function ExamResults({ exam, attempt }: { exam: DSBlancExamPublic; attempt: DSBlancAttemptResponse }) {
  const answerByExercise = new Map(attempt.answers.map((item) => [item.exercise_index, item.answer]));

  return (
    <div className="space-y-4">
      {exam.mode !== "generated" ? (
        <Alert tone="warning" title="Demo content">
          Demo content is not scored as a real examination. No mastery or XP was awarded.
        </Alert>
      ) : (
        <Card>
          <div className="flex flex-wrap items-center gap-2">
            <AttemptBadge kind={attempt.attempt_kind} showUnknown />
            {attempt.manual_review_required ? <AttemptBadge kind="pending_review" /> : null}
            {attempt.is_late ? <Badge tone="warning">Submitted late</Badge> : null}
          </div>
          {attempt.manual_review_required ? (
            <p className="mt-3 text-sm font-medium text-warning-800">
              Manual review is needed for one or more answers. StudyLens has not invented a total score.
            </p>
          ) : (
            <p className="mt-3 text-2xl font-semibold tabular-nums text-ink">
              Final score: {attempt.score} / {attempt.possible_points} points ({attempt.percentage}%)
            </p>
          )}
          <p className="mt-1 text-sm text-ink-muted">{attemptCountingNote(attempt)}</p>
        </Card>
      )}

      {attempt.results.map((result) => {
        const question = exam.questions[result.exercise_index];
        const answer = answerByExercise.get(result.exercise_index);
        return (
          <Card key={result.exercise_index} padding="none">
            <details open className="group">
              <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-2 px-5 py-4 text-[15px] font-semibold text-ink [&::-webkit-details-marker]:hidden">
                <span>Exercise {result.exercise_index + 1}</span>
                <span className="text-sm font-medium tabular-nums text-ink-muted">
                  {result.status === "graded" && result.earned_points !== null
                    ? `${result.earned_points} / ${result.possible_points} points`
                    : "Manual review needed"}
                </span>
              </summary>
              <div className="space-y-3 border-t border-line px-5 py-4 text-sm">
                {question ? <RichText className="text-[15px] leading-7">{question.question}</RichText> : null}
                <p>
                  <strong className="font-semibold">Your answer:</strong>{" "}
                  <span className="whitespace-pre-wrap text-ink-muted">{answer?.trim() ? answer : "No answer entered"}</span>
                </p>
                <div>
                  <strong className="font-semibold">Correction:</strong> <RichText>{result.expected_answer}</RichText>
                </div>
                {result.correct_elements.length > 0 ? (
                  <p className="text-accent-700">
                    <strong className="font-semibold">Correct elements:</strong> <RichText inline>{result.correct_elements.join("; ")}</RichText>
                  </p>
                ) : null}
                {result.missing_elements.length > 0 ? (
                  <p className="text-warning-800">
                    <strong className="font-semibold">Elements to improve:</strong> <RichText inline>{result.missing_elements.join("; ")}</RichText>
                  </p>
                ) : null}
                <RichText className="text-ink-muted">{result.explanation}</RichText>
                <div>
                  <p className="font-medium text-ink">Grading rubric</p>
                  <ul className="mt-1 list-disc pl-5 text-ink-muted">
                    {result.rubric.map((item, index) => (
                      <li key={index}>
                        <RichText inline>{item.criterion}</RichText> — {item.points} pts
                      </li>
                    ))}
                  </ul>
                </div>
                {result.weak_concepts.length > 0 ? (
                  <p>
                    <strong className="font-semibold">Review concepts:</strong> {result.weak_concepts.join(", ")}
                  </p>
                ) : null}
                {result.recommended_activities.length > 0 ? (
                  <div>
                    <p className="font-medium text-ink">Recommended revision</p>
                    <ul className="mt-1 list-disc pl-5 text-ink-muted">
                      {result.recommended_activities.map((activity, index) => (
                        <li key={index}>{activity}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}
                {result.source?.document ? (
                  <p className="text-xs text-ink-faint">
                    Reference: {result.source.document}, page {result.source.page ?? "?"}
                  </p>
                ) : null}
              </div>
            </details>
          </Card>
        );
      })}
    </div>
  );
}
