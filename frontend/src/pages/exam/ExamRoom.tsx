import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, Clock, ClipboardCheck, Play, RotateCcw } from "lucide-react";

import RichText from "../../components/RichText";
import { ModeBadge, ModeNote } from "../../components/Ui";
import {
  Alert,
  AttemptBadge,
  Badge,
  Button,
  ButtonLink,
  Card,
  ConfirmDialog,
  Field,
  Skeleton,
  Spinner,
  Textarea,
  cn,
  focusRing,
} from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { sourcesLabel } from "../../lib/attempts";
import { href, navigate } from "../../lib/router";
import { formatClock, useServerCountdown } from "../../lib/useServerCountdown";
import type { DSBlancAttemptResponse, DSBlancExamPublic, DSBlancSession } from "../../types";
import ExamResults from "./ExamResults";
import { ExerciseNavigator } from "./ExerciseNavigator";
import { clearDraft, isAnswered, loadDraft, saveDraft, type Answers } from "./draft";

type Stage = "loading" | "ready" | "taking" | "review" | "submitting" | "results";

/** Clock anchor taken from a session payload: server seconds plus the local time we received them. */
interface RunningSession {
  sessionId: number;
  secondsRemaining: number;
  fetchedAt: number;
}

interface RoomError {
  message: string;
  /** What the alert offers: retry the submit, restart the sitting, or nothing. */
  action?: "retry-submit" | "restart" | "reload";
}

export interface ExamRoomProps {
  moduleId: number;
  examId: number;
  /** Lets the shell's exit link ask for confirmation while an exam is running. Return true to block navigation. */
  registerExitGuard?: (guard: (() => boolean) | null) => void;
}

const DRAFT_DEBOUNCE_MS = 300;
const WARN_SECONDS = 300;
const CRITICAL_SECONDS = 60;

function toRunning(session: DSBlancSession): RunningSession {
  return { sessionId: session.session_id, secondsRemaining: session.seconds_remaining, fetchedAt: Date.now() };
}

function isLatestAttemptMissing(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404;
}

function TimerChip({ remaining }: { remaining: number }) {
  const tone =
    remaining < CRITICAL_SECONDS
      ? "border-danger-200 bg-danger-50 text-danger-700"
      : remaining < WARN_SECONDS
        ? "border-warning-200 bg-warning-50 text-warning-800"
        : "border-line bg-subtle text-ink";
  return (
    <div
      role="timer"
      aria-label="Time remaining"
      className={cn(
        "inline-flex shrink-0 items-center gap-2 rounded-md border px-2.5 py-1 text-lg font-semibold leading-7 tabular-nums sm:px-3 sm:py-1.5 sm:text-xl",
        tone,
      )}
    >
      <Clock aria-hidden="true" className="h-5 w-5" />
      {formatClock(remaining)}
    </div>
  );
}

export default function ExamRoom({ moduleId, examId, registerExitGuard }: ExamRoomProps) {
  const [stage, setStage] = useState<Stage>("loading");
  const [exam, setExam] = useState<DSBlancExamPublic | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  const [session, setSession] = useState<RunningSession | null>(null);
  const [answers, setAnswers] = useState<Answers>({});
  const [current, setCurrent] = useState(0);
  const [attempt, setAttempt] = useState<DSBlancAttemptResponse | null>(null);
  const [latestAttempt, setLatestAttempt] = useState<DSBlancAttemptResponse | null>(null);
  const [roomError, setRoomError] = useState<RoomError | null>(null);
  const [restored, setRestored] = useState(false);
  const [starting, setStarting] = useState(false);
  const [confirmBlank, setConfirmBlank] = useState(false);
  const [confirmLeave, setConfirmLeave] = useState(false);
  const [announcement, setAnnouncement] = useState("");

  // Mirrors of state for handlers that run outside React's render cycle (timers, pagehide, effects).
  const stageRef = useRef(stage);
  const examRef = useRef(exam);
  const sessionRef = useRef(session);
  const answersRef = useRef(answers);
  stageRef.current = stage;
  examRef.current = exam;
  sessionRef.current = session;
  answersRef.current = answers;

  const submitLockRef = useRef(false);
  const autoSubmitRef = useRef(false);
  const startLockRef = useRef(false);
  /** Bumped on every resync and start so a slower, older session response is ignored. */
  const sessionRequestRef = useRef(0);
  const announcedRef = useRef({ warn: false, critical: false });

  const running = stage === "taking" || stage === "review" || stage === "submitting";
  const remaining = useServerCountdown(running && session ? session.secondsRemaining : null, session?.fetchedAt ?? 0);

  const questions = exam?.questions ?? [];
  const answeredCount = questions.filter((question) => isAnswered(answers, question.exercise_index)).length;
  const blankCount = questions.length - answeredCount;

  const enterTaking = useCallback(
    (next: RunningSession, options: { keepAnswers?: boolean } = {}) => {
      const restoredAnswers = options.keepAnswers ? answersRef.current : loadDraft(examId, next.sessionId);
      answersRef.current = restoredAnswers;
      setAnswers(restoredAnswers);
      setSession(next);
      sessionRef.current = next;
      autoSubmitRef.current = false;
      announcedRef.current = { warn: false, critical: false };
      setCurrent(0);
      setStage("taking");
      return restoredAnswers;
    },
    [examId],
  );

  // Initial load: exam, then any running session (restore) or the latest attempt (retake note).
  useEffect(() => {
    let cancelled = false;
    setStage("loading");
    setLoadError(null);
    setRoomError(null);

    async function load() {
      try {
        const [loadedExam, activeResult] = await Promise.all([
          api.getDSBlanc(moduleId, examId),
          // A failed check is not fatal: starting is idempotent and resumes a running sitting.
          api.getActiveDSBlancSession(moduleId, examId).then(
            (value) => ({ ok: true as const, value }),
            () => ({ ok: false as const }),
          ),
        ]);
        if (cancelled) return;
        setExam(loadedExam);
        if (!activeResult.ok) {
          setRoomError({
            message:
              "Could not check for an in-progress sitting. If you already started this exam, Start resumes it with your saved answers.",
          });
        }
        const active = activeResult.ok ? activeResult.value : { session: null };
        if (active.session && !active.session.submitted) {
          enterTaking(toRunning(active.session));
          setRestored(true);
          return;
        }
        try {
          const latest = await api.getLatestDSBlancAttempt(moduleId, examId);
          if (!cancelled) setLatestAttempt(latest);
        } catch (error) {
          if (!isLatestAttemptMissing(error) && !cancelled) {
            setLatestAttempt(null);
          }
        }
        if (!cancelled) setStage("ready");
      } catch (error) {
        if (!cancelled) {
          setLoadError(error instanceof Error ? error.message : "Failed to open this DS Blanc");
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [moduleId, examId, reloadTick, enterTaking]);

  // Draft persistence: debounce on change, flush on pagehide.
  const flushDraft = useCallback(() => {
    const active = sessionRef.current;
    if (!active || stageRef.current === "loading" || stageRef.current === "ready" || stageRef.current === "results") {
      return;
    }
    saveDraft(examId, active.sessionId, answersRef.current);
  }, [examId]);

  useEffect(() => {
    if (!session || !(stage === "taking" || stage === "review")) {
      return;
    }
    const timeout = window.setTimeout(flushDraft, DRAFT_DEBOUNCE_MS);
    return () => window.clearTimeout(timeout);
  }, [answers, session, stage, flushDraft]);

  useEffect(() => {
    window.addEventListener("pagehide", flushDraft);
    return () => {
      window.removeEventListener("pagehide", flushDraft);
      // Leaving the room (exit link, browser back) cancels the debounce above; save the last keystrokes now.
      flushDraft();
    };
  }, [flushDraft]);

  const showLatestResults = useCallback(
    (result: DSBlancAttemptResponse) => {
      const active = sessionRef.current;
      if (active) {
        clearDraft(examId, active.sessionId);
      }
      setAttempt(result);
      setSession(null);
      sessionRef.current = null;
      setRoomError(null);
      setConfirmBlank(false);
      setStage("results");
      stageRef.current = "results";
    },
    [examId],
  );

  const submit = useCallback(async () => {
    const currentExam = examRef.current;
    if (!currentExam || submitLockRef.current) {
      return;
    }
    submitLockRef.current = true;
    const previous: Stage = stageRef.current === "review" ? "review" : "taking";
    setConfirmBlank(false);
    setRoomError(null);
    flushDraft();
    setStage("submitting");
    stageRef.current = "submitting";
    try {
      const result = await api.submitDSBlanc(
        moduleId,
        examId,
        currentExam.questions.map((question) => ({
          exercise_index: question.exercise_index,
          answer: answersRef.current[question.exercise_index] ?? "",
        })),
      );
      showLatestResults(result);
      return;
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        if (/start this ds blanc/i.test(error.message)) {
          setRoomError({ message: error.message, action: "restart" });
          setStage(previous);
          submitLockRef.current = false;
          return;
        }
        // Already submitted (another tab, or a timed-out request that did reach the server): show what was recorded.
        try {
          const latest = await api.getLatestDSBlancAttempt(moduleId, examId);
          if (latest) {
            showLatestResults(latest);
            return;
          }
        } catch {
          // fall through to the generic failure below
        }
      }
      // The draft stays in localStorage so nothing is lost; the student can retry.
      setRoomError({
        message: `${error instanceof Error ? error.message : "Failed to submit DS Blanc"} Your answers are saved on this device.`,
        action: "retry-submit",
      });
      setStage(previous);
      submitLockRef.current = false;
    }
  }, [moduleId, examId, flushDraft, showLatestResults]);

  const requestSubmit = useCallback(() => {
    if (submitLockRef.current) {
      return;
    }
    if (answeredCount === 0) {
      setConfirmBlank(true);
      return;
    }
    void submit();
  }, [answeredCount, submit]);

  // Auto-submit exactly once when the server-anchored clock reaches zero.
  useEffect(() => {
    if (remaining === 0 && (stage === "taking" || stage === "review") && !autoSubmitRef.current) {
      autoSubmitRef.current = true;
      void submit();
    }
  }, [remaining, stage, submit]);

  // Screen-reader announcements only at 5 minutes and 1 minute.
  useEffect(() => {
    if (remaining === null || remaining === 0) {
      return;
    }
    if (remaining <= CRITICAL_SECONDS && !announcedRef.current.critical) {
      announcedRef.current = { warn: true, critical: true };
      setAnnouncement("1 minute remaining");
    } else if (remaining <= WARN_SECONDS && !announcedRef.current.warn) {
      announcedRef.current.warn = true;
      setAnnouncement("5 minutes remaining");
    }
  }, [remaining]);

  // Returning to the tab: the browser may have throttled timers, so re-anchor to the server.
  useEffect(() => {
    async function resync() {
      if (document.visibilityState !== "visible") return;
      if (stageRef.current !== "taking" && stageRef.current !== "review") return;
      const token = ++sessionRequestRef.current;
      const expectedId = sessionRef.current?.sessionId;
      // Anchor on the request start: the clock can only run slightly early, never late.
      const requestedAt = Date.now();
      const stale = () =>
        token !== sessionRequestRef.current ||
        sessionRef.current?.sessionId !== expectedId ||
        (stageRef.current !== "taking" && stageRef.current !== "review");
      let active;
      try {
        active = await api.getActiveDSBlancSession(moduleId, examId);
      } catch {
        // Keep the local clock; the next visibility change tries again.
        return;
      }
      if (stale()) return;
      if (active.session && !active.session.submitted && active.session.session_id === expectedId) {
        const next = { ...toRunning(active.session), fetchedAt: requestedAt };
        sessionRef.current = next;
        setSession(next);
        return;
      }
      if (submitLockRef.current) return;
      // This sitting is no longer running: it was submitted from another tab or device.
      try {
        const latest = await api.getLatestDSBlancAttempt(moduleId, examId);
        if (!latest) throw new Error("no submitted attempt found");
        if (!stale()) showLatestResults(latest);
      } catch {
        if (!stale()) {
          setRoomError({
            message: "This sitting was submitted from another tab or device. Reload to see the result.",
            action: "reload",
          });
        }
      }
    }
    document.addEventListener("visibilitychange", resync);
    return () => document.removeEventListener("visibilitychange", resync);
  }, [moduleId, examId, showLatestResults]);

  // The shell's exit link asks us first while an exam is running.
  useEffect(() => {
    if (!registerExitGuard) return;
    registerExitGuard(() => {
      if (stageRef.current === "taking" || stageRef.current === "review" || stageRef.current === "submitting") {
        setConfirmLeave(true);
        return true;
      }
      return false;
    });
    return () => registerExitGuard(null);
  }, [registerExitGuard]);

  async function start(options: { keepAnswers?: boolean } = {}) {
    if (startLockRef.current) return;
    startLockRef.current = true;
    setStarting(true);
    setRoomError(null);
    sessionRequestRef.current += 1;
    try {
      // The backend start is idempotent: it returns the running session instead of creating another.
      const started = await api.startDSBlancSession(moduleId, examId);
      sessionRequestRef.current += 1;
      const previous = sessionRef.current;
      enterTaking(toRunning(started), options);
      if (options.keepAnswers) {
        if (previous && previous.sessionId !== started.session_id) {
          clearDraft(examId, previous.sessionId);
        }
        saveDraft(examId, started.session_id, answersRef.current);
      }
      setRestored(false);
    } catch (error) {
      setRoomError({ message: error instanceof Error ? error.message : "Failed to start DS Blanc" });
    } finally {
      startLockRef.current = false;
      setStarting(false);
    }
  }

  function setAnswer(index: number, value: string) {
    setAnswers((existing) => ({ ...existing, [index]: value }));
  }

  function retake() {
    setLatestAttempt(attempt);
    setAttempt(null);
    setAnswers({});
    answersRef.current = {};
    submitLockRef.current = false;
    setRoomError(null);
    setStage("ready");
  }

  const backToModule = href({ name: "module", moduleId, tab: "exams" });

  if (stage === "loading" && !loadError) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 px-4 py-8 sm:px-6" aria-busy="true" aria-label="Loading exam">
        <Skeleton className="h-8 w-72" />
        <Skeleton className="h-4 w-48" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  if (loadError || !exam) {
    return (
      <div className="mx-auto max-w-2xl space-y-4 px-4 py-8 sm:px-6">
        <Alert
          tone="danger"
          action={
            <div className="flex gap-2">
              <Button size="sm" variant="secondary" onClick={() => setReloadTick((tick) => tick + 1)}>
                Retry
              </Button>
              <ButtonLink size="sm" variant="ghost" href={backToModule}>
                Back to module
              </ButtonLink>
            </div>
          }
        >
          {loadError ?? "This DS Blanc could not be loaded."}
        </Alert>
      </div>
    );
  }

  const question = questions[current];
  const lastIndex = questions.length - 1;
  const submittingNow = stage === "submitting";
  const clockRunning = running && remaining !== null;

  const errorAlert = roomError ? (
    <Alert
      tone="danger"
      onDismiss={() => setRoomError(null)}
      dismissLabel="Dismiss error"
      action={
        roomError.action === "retry-submit" ? (
          <Button size="sm" variant="secondary" onClick={() => void submit()}>
            Retry submit
          </Button>
        ) : roomError.action === "reload" ? (
          <Button size="sm" variant="secondary" onClick={() => setReloadTick((tick) => tick + 1)}>
            Reload
          </Button>
        ) : roomError.action === "restart" ? (
          <Button size="sm" variant="secondary" loading={starting} onClick={() => void start({ keepAnswers: true })}>
            Start this DS Blanc again
          </Button>
        ) : undefined
      }
    >
      {roomError.message}
    </Alert>
  ) : null;

  const timerHeader = running ? (
    <div className="sticky top-0 z-20 border-b border-line bg-surface">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8">
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-[15px] font-semibold leading-[22px] text-ink">{exam.title}</h1>
          <p className="text-xs text-ink-faint">
            <span className="capitalize">{exam.difficulty}</span> · Exercise {current + 1} of {questions.length} · {answeredCount} answered
          </p>
        </div>
        {clockRunning ? <TimerChip remaining={remaining} /> : null}
      </div>
      <div role="status" aria-live="polite" data-testid="timer-announcement" className="sr-only">
        {announcement}
      </div>
    </div>
  ) : null;

  return (
    <div>
      {timerHeader}
      <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        {stage === "ready" ? (
          <div className="mx-auto max-w-3xl space-y-4">
            {errorAlert}
            <Card>
              <div className="flex flex-wrap items-center gap-2">
                <ModeBadge mode={exam.mode} />
                <ModeNote mode={exam.mode} />
              </div>
              {exam.mode === "demo" ? (
                <p className="mt-2 text-xs text-warning-800">
                  This is sample content, not generated from your course. Demo activity does not count toward mastery or XP.
                </p>
              ) : null}
              <h1 className="mt-3 text-2xl font-semibold leading-8 tracking-tight text-ink">{exam.title}</h1>
              <dl className="mt-3 flex flex-wrap gap-x-8 gap-y-2 text-sm">
                <div>
                  <dt className="text-xs font-medium text-ink-faint">Duration</dt>
                  <dd className="font-medium text-ink">{exam.duration_minutes} min</dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-ink-faint">Exercises</dt>
                  <dd className="font-medium text-ink">{questions.length} exercises</dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-ink-faint">Difficulty</dt>
                  <dd className="font-medium capitalize text-ink">{exam.difficulty}</dd>
                </div>
              </dl>
              <div className="mt-4 border-t border-line pt-4">
                <p className="text-xs font-medium uppercase tracking-wide text-ink-faint">Instructions</p>
                <RichText className="mt-2 text-sm">{exam.instructions}</RichText>
              </div>
              {exam.sources.length > 0 ? (
                <p className="mt-3 text-xs text-ink-faint">Course references: {sourcesLabel(exam.sources)}</p>
              ) : null}
            </Card>

            {latestAttempt ? (
              <Alert tone="info" title="You already submitted this exam">
                <p className="flex flex-wrap items-center gap-2">
                  <AttemptBadge kind={latestAttempt.attempt_kind} showUnknown />
                  {latestAttempt.manual_review_required || latestAttempt.percentage === null
                    ? "Score pending manual review."
                    : `Latest score: ${latestAttempt.percentage}%.`}
                  <button
                    type="button"
                    onClick={() => showLatestResults(latestAttempt)}
                    className={cn("rounded font-medium text-primary-700 underline", focusRing)}
                  >
                    View results
                  </button>
                </p>
                <p className="mt-1">
                  Starting again is a practice retake: it is corrected for learning but does not count toward mastery or XP.
                </p>
              </Alert>
            ) : null}

            <div className="flex flex-wrap items-center gap-3">
              <Button size="lg" icon={Play} loading={starting} onClick={() => void start()}>
                {latestAttempt ? "Start practice retake" : "Start examination"}
              </Button>
              <ButtonLink size="lg" variant="ghost" href={backToModule}>
                Back to module
              </ButtonLink>
            </div>
            <p className="text-xs text-ink-faint">
              The timer runs on the server and keeps running if you leave. Your answers are saved on this device while you work.
            </p>
          </div>
        ) : null}

        {(stage === "taking" || stage === "review" || stage === "submitting") && exam ? (
          <div className="space-y-4">
            {restored ? (
              <Alert tone="info" onDismiss={() => setRestored(false)}>
                Restored your in-progress attempt.
              </Alert>
            ) : null}
            {errorAlert}
            {remaining === 0 && !submittingNow && !roomError ? (
              <Alert tone="warning">Time is up. Submitting your answers…</Alert>
            ) : null}

            <div className="lg:grid lg:grid-cols-[200px_minmax(0,1fr)] lg:gap-8">
              <div className="mb-4 lg:sticky lg:top-24 lg:mb-0 lg:self-start">
                <ExerciseNavigator
                  questions={questions}
                  answers={answers}
                  current={current}
                  disabled={submittingNow}
                  onSelect={(index) => {
                    setCurrent(index);
                    setStage("taking");
                  }}
                />
              </div>

              <div className="min-w-0">
                {submittingNow ? (
                  <Card className="flex items-center gap-3">
                    <Spinner className="h-5 w-5" />
                    <p className="text-sm font-medium text-ink">Submitting and correcting…</p>
                  </Card>
                ) : stage === "taking" && question ? (
                  <Card className="space-y-5">
                    <div className="flex items-center justify-between gap-3">
                      <h2 className="text-lg font-semibold text-ink">Exercise {current + 1}</h2>
                      <Badge tone="neutral">{question.points} points</Badge>
                    </div>
                    <RichText className="text-[15px] leading-7">{question.question}</RichText>
                    {question.answer_type === "choice" ? (
                      <fieldset className="space-y-2">
                        <legend className="mb-2 text-[13px] font-medium text-ink">Choose your answer</legend>
                        {question.options.map((option, index) => {
                          const selected = answers[question.exercise_index] === option;
                          return (
                            <label
                              key={index}
                              className={cn(
                                "flex cursor-pointer items-start gap-3 rounded-lg border px-4 py-3 text-[15px] transition-colors duration-150",
                                selected ? "border-primary-500 bg-primary-50" : "border-line hover:bg-subtle",
                              )}
                            >
                              <input
                                type="radio"
                                name={`ds-${exam.exam_id}-${question.exercise_index}`}
                                checked={selected}
                                onChange={() => setAnswer(question.exercise_index, option)}
                                className={cn("mt-1 accent-primary-600", focusRing)}
                              />
                              <span className="min-w-0">
                                <RichText inline>{option}</RichText>
                              </span>
                            </label>
                          );
                        })}
                      </fieldset>
                    ) : (
                      <Field label="Your answer" hint="Show your reasoning and explain each step.">
                        <Textarea
                          value={answers[question.exercise_index] ?? ""}
                          onChange={(event) => setAnswer(question.exercise_index, event.target.value)}
                          maxLength={10000}
                          rows={10}
                          className="min-h-[14rem] resize-y text-[15px] leading-7"
                        />
                      </Field>
                    )}
                    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-4">
                      <Button variant="secondary" icon={ArrowLeft} disabled={current === 0} onClick={() => setCurrent(Math.max(0, current - 1))}>
                        Previous
                      </Button>
                      <div className="flex flex-wrap items-center gap-2">
                        <Button
                          variant="secondary"
                          disabled={current >= lastIndex}
                          onClick={() => setCurrent(Math.min(lastIndex, current + 1))}
                        >
                          Next
                          <ArrowRight aria-hidden="true" className="h-4 w-4" />
                        </Button>
                        <Button icon={ClipboardCheck} onClick={() => setStage("review")}>
                          Review &amp; submit
                        </Button>
                      </div>
                    </div>
                  </Card>
                ) : stage === "review" ? (
                  <Card className="space-y-4">
                    <div>
                      <h2 className="text-lg font-semibold text-ink">Review before submission</h2>
                      <p className="mt-0.5 text-sm text-ink-muted">
                        {answeredCount} of {questions.length} exercises answered.
                      </p>
                    </div>
                    {blankCount > 0 ? (
                      <Alert tone="warning">
                        {blankCount} {blankCount === 1 ? "exercise is" : "exercises are"} blank. Blank answers score 0, but you can still submit.
                      </Alert>
                    ) : null}
                    <ol className="divide-y divide-line rounded-lg border border-line">
                      {questions.map((item) => {
                        const answered = isAnswered(answers, item.exercise_index);
                        return (
                          <li key={item.exercise_index} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
                            <div className="min-w-0 flex-1 basis-48">
                              <p className="text-sm font-medium text-ink">Exercise {item.exercise_index + 1}</p>
                              <p className="mt-0.5 line-clamp-2 whitespace-pre-wrap break-words text-[13px] text-ink-muted">
                                {answered ? answers[item.exercise_index].trim() : "No answer entered"}
                              </p>
                            </div>
                            <div className="flex items-center gap-2">
                              <Badge tone={answered ? "success" : "warning"} dot>
                                {answered ? "Answered" : "Blank"}
                              </Badge>
                              <Button
                                size="sm"
                                variant="ghost"
                                onClick={() => {
                                  setCurrent(item.exercise_index);
                                  setStage("taking");
                                }}
                                aria-label={`Edit exercise ${item.exercise_index + 1}`}
                              >
                                Edit
                              </Button>
                            </div>
                          </li>
                        );
                      })}
                    </ol>
                    <p className="text-xs text-ink-faint">
                      The timer continues while you review. Expected answers and rubric details appear only after submission.
                    </p>
                    <div className="flex flex-wrap gap-3">
                      <Button variant="secondary" onClick={() => setStage("taking")}>
                        Return to exam
                      </Button>
                      <Button size="lg" icon={CheckCircle2} onClick={requestSubmit}>
                        Submit complete exam
                      </Button>
                    </div>
                  </Card>
                ) : null}
              </div>
            </div>
          </div>
        ) : null}

        {stage === "results" && attempt ? (
          <div className="mx-auto max-w-3xl space-y-4">
            <div>
              <h1 className="text-2xl font-semibold leading-8 tracking-tight text-ink">{exam.title}</h1>
              <p className="mt-1 text-sm text-ink-muted">Results and correction</p>
            </div>
            <ExamResults exam={exam} attempt={attempt} />
            <div className="flex flex-wrap gap-3">
              <ButtonLink href={backToModule}>Back to module</ButtonLink>
              <Button variant="secondary" icon={RotateCcw} onClick={retake}>
                Retake as practice
              </Button>
            </div>
          </div>
        ) : null}
      </div>

      <ConfirmDialog
        open={confirmBlank}
        tone="warning"
        title="Submit blank exam?"
        description="All answers are blank. Submit anyway? Blank answers score 0."
        confirmLabel="Submit anyway"
        onConfirm={() => void submit()}
        onCancel={() => setConfirmBlank(false)}
      />
      <ConfirmDialog
        open={confirmLeave}
        title="Leave the exam?"
        description="Your timer keeps running. Leave the exam? Your answers stay saved on this device."
        confirmLabel="Leave exam"
        onConfirm={() => {
          setConfirmLeave(false);
          navigate({ name: "module", moduleId, tab: "exams" });
        }}
        onCancel={() => setConfirmLeave(false)}
      />
    </div>
  );
}
