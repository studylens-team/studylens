import { useEffect, useState } from "react";
import { ChevronDown, ClipboardCheck, Plus, Sparkles } from "lucide-react";

import { ModeBadge } from "../../../components/Ui";
import { Alert, AttemptBadge, Badge, Button, ButtonLink, Card, CardHeader, EmptyState, Field, Input, Select, Skeleton } from "../../../components/ui";
import { api } from "../../../lib/api";
import { href } from "../../../lib/router";
import { formatClock, useServerCountdown } from "../../../lib/useServerCountdown";
import type { DSBlancAttemptResponse, DSBlancExamPublic, DSBlancSession } from "../../../types";
import { useModuleData } from "../ModuleContext";
import { DEMO_HELPER, GENERATING_HELPER, NEEDS_DOCUMENTS_HELPER } from "../copy";
import { useElapsedSeconds } from "../useElapsedSeconds";

interface ExamStatus {
  session: DSBlancSession | null;
  attempt: DSBlancAttemptResponse | null;
  fetchedAt: number;
}

/** Per-exam status: active session and latest submitted attempt. Failures leave the exam as "not started". */
function useExamStatuses(moduleId: number, exams: DSBlancExamPublic[]) {
  const [statuses, setStatuses] = useState<Record<number, ExamStatus>>({});
  const key = exams.map((exam) => exam.exam_id).join(",");

  useEffect(() => {
    let cancelled = false;
    const missing = exams.filter((exam) => !(exam.exam_id in statuses));
    if (missing.length === 0) {
      return;
    }
    void Promise.all(
      missing.map(async (exam): Promise<[number, ExamStatus]> => {
        const [sessionResult, attemptResult] = await Promise.allSettled([
          api.getActiveDSBlancSession(moduleId, exam.exam_id),
          api.getLatestDSBlancAttempt(moduleId, exam.exam_id),
        ]);
        const session = sessionResult.status === "fulfilled" ? sessionResult.value.session : null;
        // A 404 simply means "never submitted"; any other failure also degrades to "no attempt".
        const attempt = attemptResult.status === "fulfilled" ? attemptResult.value : null;
        return [exam.exam_id, { session: session && !session.submitted ? session : null, attempt, fetchedAt: Date.now() }];
      }),
    ).then((entries) => {
      if (!cancelled) {
        setStatuses((current) => ({ ...current, ...Object.fromEntries(entries) }));
      }
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [moduleId, key]);

  return statuses;
}

function InProgressBadge({ status }: { status: ExamStatus }) {
  const remaining = useServerCountdown(status.session?.seconds_remaining ?? null, status.fetchedAt);
  return (
    <Badge tone="primary" dot>
      {remaining === 0 ? "Time is up · open to submit" : `In progress${remaining !== null ? ` · ${formatClock(remaining)} left` : ""}`}
    </Badge>
  );
}

function StatusBadges({ status }: { status: ExamStatus | undefined }) {
  if (!status) {
    return <Skeleton className="h-5 w-24" />;
  }
  if (status.session) {
    return <InProgressBadge status={status} />;
  }
  if (status.attempt) {
    const { attempt } = status;
    return (
      <>
        <Badge tone="neutral">
          Submitted ·{" "}
          {attempt.manual_review_required || attempt.percentage === null ? "score pending" : `${attempt.percentage}%`}
        </Badge>
        <AttemptBadge kind={attempt.attempt_kind} showUnknown />
        {attempt.manual_review_required ? <AttemptBadge kind="pending_review" /> : null}
      </>
    );
  }
  return <Badge tone="neutral">Not started</Badge>;
}

export default function ExamsTab() {
  const { moduleId, documents, dsBlancs, setDsBlancs, summary, quiz, dsGeneration } = useModuleData();
  const hasDocuments = documents.length > 0;
  const aiBusy = summary.busy || quiz.busy || dsGeneration.busy;
  const elapsed = useElapsedSeconds(dsGeneration.busy);
  const statuses = useExamStatuses(moduleId, dsBlancs);

  const [formOpen, setFormOpen] = useState(dsBlancs.length === 0);
  const [difficulty, setDifficulty] = useState("medium");
  const [duration, setDuration] = useState(60);
  const [numQuestions, setNumQuestions] = useState(5);
  const [topics, setTopics] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [createdId, setCreatedId] = useState<number | null>(null);

  function generate() {
    setCreatedId(null);
    if (!hasDocuments) {
      setValidationError("Upload a course PDF before generating a DS Blanc.");
      return;
    }
    if (!Number.isInteger(duration) || duration < 1) {
      setValidationError("The exam duration must be at least 1 minute.");
      return;
    }
    if (!Number.isInteger(numQuestions) || numQuestions < 1) {
      setValidationError("The number of exercises must be at least 1.");
      return;
    }
    setValidationError(null);
    void dsGeneration.run(
      (signal) =>
        api.generateDSBlanc(
          moduleId,
          { difficulty, duration_minutes: duration, num_questions: numQuestions, topics },
          signal,
        ),
      {
        fallback: "Failed to generate DS Blanc",
        cancelled: "The browser stopped waiting for DS Blanc generation. The server may continue processing until its deadline.",
      },
      (result) => {
        const saved: DSBlancExamPublic = {
          exam_id: result.exam_id,
          module_id: result.module_id,
          mode: result.mode,
          title: result.exam.title,
          duration_minutes: result.exam.duration_minutes,
          difficulty: result.exam.difficulty,
          instructions: result.exam.instructions,
          questions: result.exam.questions,
          sources: result.sources,
          created_at: result.created_at,
        };
        setDsBlancs((current) => [saved, ...current.filter((exam) => exam.exam_id !== saved.exam_id)]);
        setCreatedId(saved.exam_id);
        setFormOpen(false);
      },
    );
  }

  const error = validationError ?? dsGeneration.error;
  const created = createdId !== null ? dsBlancs.find((exam) => exam.exam_id === createdId) : undefined;

  return (
    <div className="space-y-6">
      {error ? (
        <Alert
          tone="danger"
          onDismiss={() => {
            setValidationError(null);
            dsGeneration.clearMessages();
          }}
          dismissLabel="Dismiss error"
        >
          {error}
        </Alert>
      ) : null}
      {dsGeneration.notice ? (
        <Alert tone="info" onDismiss={dsGeneration.clearMessages}>
          {dsGeneration.notice}
        </Alert>
      ) : null}
      {created ? (
        <Alert
          tone="success"
          action={
            <ButtonLink size="sm" href={href({ name: "exam", moduleId, examId: created.exam_id })}>
              Open exam
            </ButtonLink>
          }
        >
          {created.mode === "demo" ? "Sample DS Blanc created." : "DS Blanc generated."} {created.title}
        </Alert>
      ) : null}

      <Card>
        <CardHeader
          title="DS Blanc — mock exam"
          description="Generate a source-grounded exam, then sit it in the focused exam room."
          action={
            <Button
              variant="secondary"
              size="sm"
              icon={formOpen ? ChevronDown : Plus}
              aria-expanded={formOpen}
              aria-controls="ds-generation-form"
              onClick={() => setFormOpen((open) => !open)}
            >
              {formOpen ? "Hide form" : "New DS Blanc"}
            </Button>
          }
        />
        {formOpen || dsGeneration.busy ? (
          <div id="ds-generation-form" className="mt-4">
            <div className="grid gap-4 md:grid-cols-2">
              <Field label="Difficulty">
                <Select value={difficulty} onChange={(event) => setDifficulty(event.target.value)}>
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                </Select>
              </Field>
              <Field label="Duration (minutes)">
                <Input type="number" min={1} max={300} value={duration} onChange={(event) => setDuration(Number(event.target.value))} />
              </Field>
              <Field label="Number of exercises" hint="3–5 exercises is recommended for a focused mock exam.">
                <Input type="number" min={1} max={10} value={numQuestions} onChange={(event) => setNumQuestions(Number(event.target.value))} />
              </Field>
              <Field label="Topics (optional)">
                <Input value={topics} onChange={(event) => setTopics(event.target.value)} placeholder="e.g. entropy, heat engines" />
              </Field>
            </div>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <Button onClick={generate} disabled={!hasDocuments || aiBusy} loading={dsGeneration.busy} icon={Sparkles} aria-busy={dsGeneration.busy}>
                {dsGeneration.busy ? `Generating DS Blanc… ${elapsed}s` : "Generate DS Blanc"}
              </Button>
              {dsGeneration.busy ? (
                <Button variant="secondary" onClick={dsGeneration.cancel}>
                  Cancel
                </Button>
              ) : null}
            </div>
            <p className="mt-2 text-xs text-ink-faint">
              {!hasDocuments
                ? NEEDS_DOCUMENTS_HELPER
                : dsGeneration.busy
                  ? GENERATING_HELPER
                  : dsGeneration.result?.mode === "demo"
                    ? DEMO_HELPER
                    : "Creates a timed mock exam from your uploaded course material (usually about 5–10 seconds)."}
            </p>
          </div>
        ) : null}
      </Card>

      <Card padding="none">
        <div className="p-5 pb-3">
          <CardHeader title="Your DS Blancs" description={dsBlancs.length > 0 ? `${dsBlancs.length} generated` : undefined} />
        </div>
        {dsBlancs.length === 0 ? (
          <EmptyState compact icon={ClipboardCheck} title="No DS Blanc yet" description="Generate one above to sit a timed mock exam." />
        ) : (
          <ul className="divide-y divide-line border-t border-line">
            {dsBlancs.map((exam) => (
              <li key={exam.exam_id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
                <div className="min-w-0">
                  <p className="flex flex-wrap items-center gap-2 text-sm font-medium text-ink">
                    <span className="break-words">{exam.title}</span>
                    {exam.mode === "demo" ? <ModeBadge mode={exam.mode} /> : null}
                  </p>
                  <p className="mt-0.5 text-[13px] text-ink-muted">
                    {exam.questions.length} exercises · {exam.duration_minutes} min · {exam.difficulty}
                  </p>
                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    <StatusBadges status={statuses[exam.exam_id]} />
                  </div>
                </div>
                <ButtonLink
                  href={href({ name: "exam", moduleId, examId: exam.exam_id })}
                  aria-label={`Open exam ${exam.title}`}
                >
                  Open exam
                </ButtonLink>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
