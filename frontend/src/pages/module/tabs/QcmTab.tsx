import { useEffect, useRef, useState } from "react";
import { ListChecks } from "lucide-react";

import RichText from "../../../components/RichText";
import { ModeBadge, ModeNote } from "../../../components/Ui";
import { Alert, AttemptBadge, Button, Card, CardHeader, ConfirmDialog, cn, focusRing } from "../../../components/ui";
import { api } from "../../../lib/api";
import { sourcesLabel } from "../../../lib/attempts";
import { useModuleData } from "../ModuleContext";
import { DEMO_HELPER, GENERATING_HELPER, NEEDS_DOCUMENTS_HELPER, questionCountLabel } from "../copy";
import { useElapsedSeconds } from "../useElapsedSeconds";

export default function QcmTab() {
  const { moduleId, documents, summary, quiz, dsGeneration, quizAttempt, setQuizAttempt, quizAnswers, setQuizAnswers, refreshStats } =
    useModuleData();
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [confirmBlank, setConfirmBlank] = useState(false);
  const submitLockRef = useRef(false);
  const resultRef = useRef<HTMLDivElement>(null);

  const generated = quiz.result;
  const hasDocuments = documents.length > 0;
  const aiBusy = summary.busy || quiz.busy || dsGeneration.busy;
  const elapsed = useElapsedSeconds(quiz.busy);
  const answeredCount = Object.keys(quizAnswers).length;

  useEffect(() => {
    if (quizAttempt) {
      resultRef.current?.scrollIntoView?.({ behavior: "smooth", block: "start" });
    }
  }, [quizAttempt]);

  function generate() {
    if (!hasDocuments) {
      return;
    }
    setSubmitError(null);
    void quiz.run(
      (signal) => api.generateQuiz(moduleId, signal),
      {
        fallback: "Failed to generate quiz",
        cancelled: "The browser stopped waiting for QCM generation. The server may continue processing until its deadline.",
      },
      () => {
        setQuizAttempt(null);
        setQuizAnswers({});
        submitLockRef.current = false;
      },
    );
  }

  async function submit() {
    setConfirmBlank(false);
    if (!generated || quizAttempt || submitting || submitLockRef.current) {
      return;
    }
    const answersList = generated.questions.map((_question, index) => ({
      question_index: index,
      chosen_answer: quizAnswers[index] ?? "",
    }));

    submitLockRef.current = true;
    setSubmitting(true);
    setSubmitError(null);
    let submitted = false;
    try {
      const result = await api.submitQuizAnswers(moduleId, generated.quiz_id, answersList);
      submitted = true;
      setQuizAttempt(result);
      await refreshStats();
    } catch (error) {
      setSubmitError(error instanceof Error ? error.message : "Failed to submit quiz");
    } finally {
      if (!submitted) {
        submitLockRef.current = false;
      }
      setSubmitting(false);
    }
  }

  function requestSubmit() {
    if (answeredCount === 0) {
      setConfirmBlank(true);
      return;
    }
    void submit();
  }

  const error = quiz.error ?? submitError;

  return (
    <div className="space-y-6">
      {error ? (
        <Alert
          tone="danger"
          onDismiss={() => {
            quiz.clearMessages();
            setSubmitError(null);
          }}
          dismissLabel="Dismiss error"
        >
          {error}
        </Alert>
      ) : null}
      {quiz.notice ? (
        <Alert tone="info" onDismiss={quiz.clearMessages}>
          {quiz.notice}
        </Alert>
      ) : null}

      <Card>
        <CardHeader title="Source-grounded QCM" description="Creates multiple-choice questions from your uploaded course material." />
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button onClick={generate} disabled={!hasDocuments || aiBusy} loading={quiz.busy} icon={ListChecks} aria-busy={quiz.busy}>
            {quiz.busy ? `Generating QCM… ${elapsed}s` : generated ? "Generate a new QCM" : "Generate QCM"}
          </Button>
          {quiz.busy ? (
            <Button variant="secondary" onClick={quiz.cancel}>
              Cancel
            </Button>
          ) : null}
        </div>
        <p className="mt-2 text-xs text-ink-faint">
          {!hasDocuments
            ? NEEDS_DOCUMENTS_HELPER
            : quiz.busy
              ? GENERATING_HELPER
              : generated?.mode === "demo"
                ? DEMO_HELPER
                : "Usually takes about 5–10 seconds."}
        </p>
      </Card>

      {generated ? (
        <Card className="max-w-3xl">
          <div className="flex flex-wrap items-center gap-2">
            <ModeBadge mode={generated.mode} />
            <ModeNote mode={generated.mode} />
          </div>
          <p className="mt-2 text-xs text-ink-faint">{questionCountLabel(generated.questions.length)}</p>

          <div className="mt-4 space-y-4">
            {generated.questions.map((question, index) => (
              <fieldset key={index} className="rounded-lg border border-line p-4">
                <legend className="px-1 text-sm font-medium text-ink">
                  <RichText inline>{question.question}</RichText>
                </legend>
                <div className="mt-2 space-y-1.5">
                  {question.options.map((option, optionIndex) => {
                    const selected = quizAnswers[index] === option;
                    return (
                      <label
                        key={optionIndex}
                        className={cn(
                          "flex cursor-pointer items-start gap-3 rounded-md border px-3 py-2 text-sm transition-colors duration-150",
                          selected ? "border-primary-500 bg-primary-50" : "border-line hover:bg-subtle",
                          quizAttempt && "cursor-default",
                        )}
                      >
                        <input
                          type="radio"
                          name={`quiz-${generated.quiz_id}-question-${index}`}
                          checked={selected}
                          disabled={quizAttempt !== null}
                          onChange={() => setQuizAnswers((current) => ({ ...current, [index]: option }))}
                          className={cn("mt-0.5 accent-primary-600", focusRing)}
                        />
                        <span className="min-w-0">
                          <RichText inline>{option}</RichText>
                        </span>
                      </label>
                    );
                  })}
                </div>
              </fieldset>
            ))}
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button
              onClick={requestSubmit}
              disabled={generated.questions.length === 0 || quizAttempt !== null}
              loading={submitting}
            >
              {quizAttempt ? "Quiz submitted" : submitting ? "Submitting..." : "Submit Quiz"}
            </Button>
            <p className="text-xs text-ink-faint">
              Answered {answeredCount} of {generated.questions.length}
            </p>
          </div>

          {quizAttempt ? (
            <div ref={resultRef} aria-live="polite" className="mt-6 scroll-mt-6 border-t border-line pt-5">
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-xs font-medium uppercase tracking-wide text-ink-faint">Results</p>
                <AttemptBadge kind={quizAttempt.attempt_kind} showUnknown />
              </div>
              <p className="mt-2 text-lg font-semibold tabular-nums text-ink">
                Score: {quizAttempt.score} / {quizAttempt.total} ({quizAttempt.percentage}%)
              </p>
              {quizAttempt.attempt_kind === "demo" ? (
                <p className="mt-1 text-sm font-medium text-warning-800">Demo activity: no mastery or XP was awarded.</p>
              ) : quizAttempt.attempt_kind === "practice" ? (
                <p className="mt-1 text-sm font-medium text-ink-muted">
                  Practice attempt: only your first attempt at this quiz counts toward mastery and XP.
                </p>
              ) : (
                <p className="mt-1 text-sm font-medium text-accent-700">+{quizAttempt.xp} XP earned</p>
              )}
              <div className="mt-4 space-y-3">
                {quizAttempt.results.map((result, resultIndex) => (
                  <div key={resultIndex} className="rounded-lg border border-line p-4">
                    <div className="text-sm font-medium text-ink">
                      <RichText>{result.question}</RichText>
                    </div>
                    <p className={cn("mt-2 text-sm font-medium", result.is_correct ? "text-accent-700" : "text-danger-700")}>
                      {result.is_correct ? "Correct" : "Incorrect"} — Correct answer: <RichText inline>{result.correct_answer}</RichText>
                    </p>
                    <p className="mt-2 text-sm text-ink-muted">
                      Your answer: {result.chosen_answer ? <RichText inline>{result.chosen_answer}</RichText> : "No answer selected"}
                    </p>
                    {result.explanation ? <RichText className="mt-2 text-sm text-ink-muted">{result.explanation}</RichText> : null}
                  </div>
                ))}
              </div>
            </div>
          ) : null}

          {generated.mode === "generated" && generated.sources.length > 0 ? (
            <p className="mt-4 text-xs text-ink-faint">Sources: {sourcesLabel(generated.sources)}</p>
          ) : null}
        </Card>
      ) : null}

      <ConfirmDialog
        open={confirmBlank}
        tone="warning"
        title="Submit without answers?"
        description="You haven't answered any question. Submit anyway? Blank answers score 0."
        confirmLabel="Submit anyway"
        onConfirm={() => void submit()}
        onCancel={() => setConfirmBlank(false)}
      />
    </div>
  );
}
