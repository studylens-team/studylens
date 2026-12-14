import { useEffect, useRef, useState } from "react";
import { CalendarDays, Plus, Trash2 } from "lucide-react";

import { Alert, Button, Card, CardHeader, ConfirmDialog, EmptyState, Field, IconButton, Input } from "../../../components/ui";
import { api } from "../../../lib/api";
import { countdownText, formatShortDate, parseLocalDate } from "../../../lib/format";
import { activityMeta, formatHours, SOURCE_LABELS } from "../../../lib/studyPlan";
import type { ExamRead, StudyPlan, StudyPlanDay } from "../../../types";
import { localIsoDate } from "../../../components/modules/useModuleStats";
import { useModuleData } from "../ModuleContext";

function groupByDate(sessions: StudyPlanDay[]): Array<{ date: string | null; sessions: StudyPlanDay[] }> {
  const groups: Array<{ date: string | null; sessions: StudyPlanDay[] }> = [];
  for (const session of sessions) {
    const date = session.date ?? null;
    const last = groups[groups.length - 1];
    if (last && last.date === date) {
      last.sessions.push(session);
    } else {
      groups.push({ date, sessions: [session] });
    }
  }
  return groups;
}

function formatDayHeading(iso: string): string {
  return parseLocalDate(iso).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
}

function SummaryItem({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs font-medium text-ink-muted">{label}</dt>
      <dd className="mt-0.5 text-lg font-semibold tabular-nums text-ink">{value}</dd>
    </div>
  );
}

export function StudyPlanView({ plan }: { plan: StudyPlan }) {
  const topics = plan.topics ?? [];
  const maxTopicHours = Math.max(0.01, ...topics.map((topic) => topic.hours));
  const groups = groupByDate(plan.sessions);
  const daysLeft = plan.days_until_exam;

  return (
    <Card aria-label="Generated study plan" className="space-y-6">
      <CardHeader title="Generated study plan" description={`Exam on ${formatShortDate(plan.exam_date)}`} />
      {plan.note ? <Alert tone="warning">{plan.note}</Alert> : null}

      <dl className="grid grid-cols-3 gap-4 rounded-lg bg-subtle px-4 py-3">
        <SummaryItem label="Days until exam" value={daysLeft === undefined ? "—" : String(daysLeft)} />
        <SummaryItem label="Total hours" value={formatHours(plan.total_hours)} />
        <SummaryItem label="Sessions" value={String(plan.sessions.length)} />
      </dl>

      {topics.length > 0 ? (
        <section aria-labelledby="plan-topics" className="space-y-3">
          <h3 id="plan-topics" className="text-sm font-semibold text-ink">
            Topic distribution
          </h3>
          <ul className="space-y-3">
            {topics.map((topic) => (
              <li key={topic.topic}>
                <div className="flex items-baseline justify-between gap-3 text-sm">
                  <span className="min-w-0 truncate font-medium text-ink">{topic.topic}</span>
                  <span className="shrink-0 tabular-nums text-ink-muted">
                    {formatHours(topic.hours)} · {topic.sessions} {topic.sessions === 1 ? "session" : "sessions"}
                  </span>
                </div>
                <div
                  role="img"
                  aria-label={`${topic.topic}: ${formatHours(topic.hours)}`}
                  className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-subtle"
                >
                  <div
                    data-testid="topic-bar"
                    className="h-full rounded-full bg-primary-500"
                    style={{ width: `${Math.max(4, (topic.hours / maxTopicHours) * 100)}%` }}
                  />
                </div>
                <p className="mt-1 text-xs text-ink-muted">{SOURCE_LABELS[topic.source] ?? topic.source}</p>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section aria-labelledby="plan-timeline" className="space-y-3">
        <h3 id="plan-timeline" className="text-sm font-semibold text-ink">
          Timeline
        </h3>
        <ol className="space-y-4">
          {groups.map((group, groupIndex) => (
            <li key={`${group.date ?? "undated"}-${groupIndex}`}>
              {group.date ? (
                <h4 className="text-[13px] font-semibold text-ink-muted">{formatDayHeading(group.date)}</h4>
              ) : null}
              <ul className="mt-1.5 divide-y divide-line rounded-lg border border-line">
                {group.sessions.map((session, index) => {
                  const meta = activityMeta(session.activity);
                  const Icon = meta.icon;
                  return (
                    <li key={index} className="flex items-start gap-3 px-3 py-2.5">
                      <Icon aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-primary-700" />
                      <div className="min-w-0 flex-1">
                        <p className="break-words text-sm font-medium text-ink">
                          <span className="text-ink-muted">{meta.label}</span> · {session.topic}
                        </p>
                        {session.reason ? <p className="text-[13px] text-ink-muted">{session.reason}</p> : null}
                      </div>
                      <span className="shrink-0 text-[13px] font-medium tabular-nums text-ink">
                        {formatHours(session.hours)}
                      </span>
                    </li>
                  );
                })}
              </ul>
            </li>
          ))}
        </ol>
      </section>
    </Card>
  );
}

export default function PlanningTab() {
  const { moduleId, exams, setExams } = useModuleData();
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [examTitle, setExamTitle] = useState("");
  const [examDate, setExamDate] = useState("");
  const [examNotes, setExamNotes] = useState("");
  const [creatingExam, setCreatingExam] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<ExamRead | null>(null);

  const [studyPlan, setStudyPlan] = useState<StudyPlan | null>(null);
  const [planExamDate, setPlanExamDate] = useState("");
  const [planAvailableHours, setPlanAvailableHours] = useState(10);
  const [planWeakTopics, setPlanWeakTopics] = useState("");
  const [generatingPlan, setGeneratingPlan] = useState(false);
  const planDateTouched = useRef(false);

  // Default the plan to the nearest upcoming exam until the student picks a date themselves.
  useEffect(() => {
    if (planDateTouched.current) return;
    const today = localIsoDate();
    const next = exams
      .map((exam) => exam.exam_date)
      .filter((value) => value >= today)
      .sort()[0];
    setPlanExamDate(next ?? "");
  }, [exams]);

  async function handleCreateExam() {
    if (!examTitle.trim() || !examDate) {
      setError("Exam title and date are required.");
      return;
    }

    setCreatingExam(true);
    setError(null);
    setNotice(null);
    try {
      const createdExam = await api.createModuleExam(moduleId, {
        title: examTitle.trim(),
        exam_date: examDate,
        notes: examNotes,
      });
      setExams((current) => (current.some((exam) => exam.id === createdExam.id) ? current : [...current, createdExam]));
      setNotice(`Exam "${examTitle.trim()}" added.`);
      setExamTitle("");
      setExamDate("");
      setExamNotes("");

      try {
        setExams(await api.listModuleExams(moduleId));
      } catch (refreshError) {
        setError(
          `The exam was added successfully, but the exam list could not be refreshed. ${
            refreshError instanceof Error ? refreshError.message : ""
          }`.trim(),
        );
      }
    } catch (createError) {
      setError(createError instanceof Error ? createError.message : "Failed to create exam");
    } finally {
      setCreatingExam(false);
    }
  }

  async function handleDeleteExam(exam: ExamRead) {
    setPendingDelete(null);
    setError(null);
    setNotice(null);
    try {
      await api.deleteModuleExam(moduleId, exam.id);
      setExams((current) => current.filter((item) => item.id !== exam.id));
      setNotice("Exam deleted.");

      try {
        setExams(await api.listModuleExams(moduleId));
      } catch (refreshError) {
        setError(
          `The exam was deleted successfully, but the exam list could not be refreshed. ${
            refreshError instanceof Error ? refreshError.message : ""
          }`.trim(),
        );
      }
    } catch (deleteError) {
      setError(deleteError instanceof Error ? deleteError.message : "Failed to delete exam");
    }
  }

  async function handleGenerateStudyPlan() {
    if (!planExamDate) {
      setError("Please choose an exam date.");
      return;
    }

    setGeneratingPlan(true);
    setError(null);
    setNotice(null);
    try {
      setStudyPlan(
        await api.generateStudyPlan(moduleId, {
          exam_date: planExamDate,
          available_hours: planAvailableHours,
          weak_topics: planWeakTopics,
          today: localIsoDate(),
        }),
      );
    } catch (planError) {
      setError(planError instanceof Error ? planError.message : "Failed to generate study plan");
    } finally {
      setGeneratingPlan(false);
    }
  }

  const sortedExams = [...exams].sort((a, b) => a.exam_date.localeCompare(b.exam_date));

  return (
    <div className="space-y-6">
      {error ? (
        <Alert tone="danger" onDismiss={() => setError(null)} dismissLabel="Dismiss error">
          {error}
        </Alert>
      ) : null}
      {notice ? (
        <Alert tone="success" onDismiss={() => setNotice(null)}>
          {notice}
        </Alert>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Add exam date" description="Exams feed the countdown on your dashboard." />
          <div className="mt-4 space-y-4">
            <Field label="Exam title">
              <Input value={examTitle} onChange={(event) => setExamTitle(event.target.value)} placeholder="e.g. Final exam" />
            </Field>
            <Field label="Exam date">
              <Input type="date" value={examDate} onChange={(event) => setExamDate(event.target.value)} />
            </Field>
            <Field label="Exam notes">
              <Input value={examNotes} onChange={(event) => setExamNotes(event.target.value)} placeholder="Notes (optional)" />
            </Field>
            <Button onClick={handleCreateExam} loading={creatingExam} icon={Plus}>
              {creatingExam ? "Adding..." : "Add exam"}
            </Button>
          </div>
        </Card>

        <Card>
          <CardHeader title="Generate study plan" description="Split your available hours across topics until the exam." />
          <div className="mt-4 space-y-4">
            <Field label="Study plan exam date">
              <Input type="date" value={planExamDate} onChange={(event) => {
                  planDateTouched.current = true;
                  setPlanExamDate(event.target.value);
                }} />
            </Field>
            <Field label="Available hours">
              <Input
                type="number"
                min={1}
                max={200}
                value={planAvailableHours}
                onChange={(event) => setPlanAvailableHours(Number(event.target.value) || 10)}
              />
            </Field>
            <Field label="Weak topics">
              <Input
                value={planWeakTopics}
                onChange={(event) => setPlanWeakTopics(event.target.value)}
                placeholder="Weak topics (optional, comma-separated)"
              />
            </Field>
            <Button onClick={handleGenerateStudyPlan} loading={generatingPlan} icon={CalendarDays}>
              {generatingPlan ? "Generating..." : "Generate study plan"}
            </Button>
          </div>
        </Card>
      </div>

      <Card padding="none">
        <div className="p-5 pb-3">
          <CardHeader title="Scheduled exams" />
        </div>
        {sortedExams.length === 0 ? (
          <EmptyState compact icon={CalendarDays} title="No exams scheduled yet" description="Add an exam date to see a countdown." />
        ) : (
          <ul className="divide-y divide-line border-t border-line">
            {sortedExams.map((exam) => (
              <li key={exam.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 text-sm">
                <div className="min-w-0">
                  <p className="font-medium text-ink">
                    {exam.title} — {exam.exam_date}
                  </p>
                  <p className="text-[13px] text-ink-muted">
                    {countdownText(exam.exam_date)} · {formatShortDate(exam.exam_date)}
                    {exam.notes ? ` · ${exam.notes}` : ""}
                  </p>
                </div>
                <IconButton
                  icon={Trash2}
                  aria-label={`Delete exam "${exam.title}" scheduled for ${exam.exam_date}`}
                  onClick={() => setPendingDelete(exam)}
                  className="hover:text-danger-600"
                />
              </li>
            ))}
          </ul>
        )}
      </Card>

      {studyPlan ? <StudyPlanView plan={studyPlan} /> : null}

      <ConfirmDialog
        open={pendingDelete !== null}
        tone="danger"
        title="Delete this exam date?"
        description={pendingDelete ? `"${pendingDelete.title}" on ${pendingDelete.exam_date} will be removed.` : undefined}
        confirmLabel="Delete exam"
        onConfirm={() => pendingDelete && void handleDeleteExam(pendingDelete)}
        onCancel={() => setPendingDelete(null)}
      />
    </div>
  );
}
