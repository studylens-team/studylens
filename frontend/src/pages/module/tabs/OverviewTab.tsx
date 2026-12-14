import { ArrowRight, CalendarDays, CheckCircle2, ClipboardCheck, FileText, ListChecks, Sparkles, type LucideIcon } from "lucide-react";

import { Badge, ButtonLink, Card, CardHeader, Stat, StatRow } from "../../../components/ui";
import { countdownText, formatShortDate } from "../../../lib/format";
import { href, type ModuleTab } from "../../../lib/router";
import { useModuleData } from "../ModuleContext";
import { nextUpcomingExam } from "../helpers";

interface Step {
  tab: ModuleTab;
  icon: LucideIcon;
  title: string;
  description: string;
  cta: string;
  done: boolean;
  disabled?: boolean;
}

export default function OverviewTab() {
  const { moduleId, module, documents, progress, xp, exams, dsBlancs } = useModuleData();
  const next = nextUpcomingExam(exams);
  const hasDocuments = documents.length > 0;
  const quizCount = progress?.quizzes ?? 0;
  const dsCount = progress?.ds_blanc_exams ?? dsBlancs.length;

  const steps: Step[] = [
    {
      tab: "materials",
      icon: FileText,
      title: "Upload your course PDF",
      description: "Everything the AI generates is grounded in your documents.",
      cta: hasDocuments ? "Add more" : "Upload",
      done: hasDocuments,
    },
    {
      tab: "summary",
      icon: Sparkles,
      title: "Read an AI summary",
      description: "A source-grounded recap of the course.",
      cta: "Open summary",
      done: false,
      disabled: !hasDocuments,
    },
    {
      tab: "qcm",
      icon: ListChecks,
      title: "Practice with a QCM",
      description: "Quick multiple-choice questions with corrections.",
      cta: "Start a QCM",
      done: quizCount > 0,
      disabled: !hasDocuments,
    },
    {
      tab: "exams",
      icon: ClipboardCheck,
      title: "Sit a timed DS Blanc",
      description: "A full mock exam under exam conditions.",
      cta: dsCount > 0 ? "Open DS Blancs" : "Create a DS Blanc",
      done: (progress?.ds_blanc_attempts ?? 0) > 0,
      disabled: !hasDocuments,
    },
    {
      tab: "planning",
      icon: CalendarDays,
      title: "Plan your revision",
      description: "Add your exam date and generate a study plan.",
      cta: exams.length > 0 ? "Open planning" : "Add an exam",
      done: exams.length > 0,
    },
  ];
  const nextStepIndex = steps.findIndex((step) => !step.done && !step.disabled);

  const details = [
    { label: "Professor instructions", value: module.professor_instructions },
    { label: "Important topics", value: module.important_topics },
    { label: "Excluded topics", value: module.excluded_topics },
  ].filter((detail) => detail.value.trim());

  return (
    <div className="space-y-6">
      <StatRow>
        <Stat label="Next exam" value={next ? countdownText(next.exam_date) : "—"} hint={next ? `${next.title} · ${formatShortDate(next.exam_date)}` : "None scheduled"} />
        <Stat label="Mastery" value={`${Math.round(module.mastery_score * 100)}%`} hint={xp ? `${xp.total_xp} XP · Level ${xp.level}` : undefined} />
        <Stat label="Documents" value={documents.length} hint={`${quizCount} ${quizCount === 1 ? "quiz" : "quizzes"} generated`} />
        <Stat label="DS Blancs" value={dsCount} hint={`${progress?.ds_blanc_attempts ?? 0} submitted`} />
      </StatRow>

      <Card padding="none">
        <div className="p-5 pb-3">
          <CardHeader title="Next actions" description="A suggested path through this module." />
        </div>
        <ul className="divide-y divide-line">
          {steps.map((step, index) => {
            const Icon = step.done ? CheckCircle2 : step.icon;
            return (
              <li key={step.tab} className="flex flex-wrap items-center gap-3 px-5 py-3">
                <Icon aria-hidden="true" className={step.done ? "h-5 w-5 shrink-0 text-accent-600" : "h-5 w-5 shrink-0 text-ink-faint"} />
                <div className="min-w-0 flex-1 basis-56">
                  <p className="flex flex-wrap items-center gap-2 text-sm font-medium text-ink">
                    {step.title}
                    {index === nextStepIndex ? <Badge tone="primary">Next</Badge> : null}
                  </p>
                  <p className="text-[13px] text-ink-muted">{step.description}</p>
                </div>
                <ButtonLink
                  href={href({ name: "module", moduleId, tab: step.tab })}
                  size="sm"
                  variant={index === nextStepIndex ? "primary" : "secondary"}
                  aria-disabled={step.disabled || undefined}
                  onClick={step.disabled ? (event) => event.preventDefault() : undefined}
                  tabIndex={step.disabled ? -1 : undefined}
                >
                  {step.cta}
                  <ArrowRight aria-hidden="true" className="h-4 w-4" />
                </ButtonLink>
              </li>
            );
          })}
        </ul>
      </Card>

      {details.length > 0 ? (
        <Card>
          <CardHeader title="Course guidance" description="Used to steer what the AI generates." />
          <dl className="mt-4 grid gap-4 md:grid-cols-3">
            {details.map((detail) => (
              <div key={detail.label}>
                <dt className="text-xs font-medium uppercase tracking-wide text-ink-faint">{detail.label}</dt>
                <dd className="mt-1 whitespace-pre-wrap text-sm text-ink-muted">{detail.value}</dd>
              </div>
            ))}
          </dl>
        </Card>
      ) : null}
    </div>
  );
}
