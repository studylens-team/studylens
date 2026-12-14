import { useEffect, useState } from "react";
import { TrendingUp } from "lucide-react";

import { Alert, AttemptBadge, Badge, Card, CardHeader, EmptyState, Skeleton, Stat, StatRow } from "../../../components/ui";
import { api } from "../../../lib/api";
import { formatShortDate } from "../../../lib/format";
import type { QuizAttemptRead } from "../../../types";
import { useModuleData } from "../ModuleContext";
import { badgeLabel } from "../helpers";

export default function ProgressTab() {
  const { moduleId, progress, xp, quizAttempt } = useModuleData();
  const [attempts, setAttempts] = useState<QuizAttemptRead[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setAttempts(null);
    setError(null);
    api
      .listModuleAttempts(moduleId)
      .then((result) => !cancelled && setAttempts(result))
      .catch((err) => !cancelled && setError(err instanceof Error ? err.message : "Failed to load attempts"));
    return () => {
      cancelled = true;
    };
    // Reload when a new quiz attempt was just submitted.
  }, [moduleId, quizAttempt]);

  const provenance = progress
    ? [
        { label: "Official", value: progress.official_attempts, ds: progress.ds_blanc_official_attempts },
        { label: "Practice", value: progress.practice_attempts, ds: progress.ds_blanc_practice_attempts },
        { label: "Late", value: undefined, ds: progress.ds_blanc_late_attempts },
        { label: "Demo", value: progress.demo_attempts, ds: progress.ds_blanc_demo_attempts },
      ].filter((item) => item.value !== undefined || item.ds !== undefined)
    : [];

  return (
    <div className="space-y-6">
      {progress ? (
        <>
          <StatRow>
            <Stat label="Quizzes generated" value={progress.quizzes} />
            <Stat label="Quiz attempts" value={progress.attempts} />
            <Stat label="Average score" value={`${progress.average_percentage}%`} />
            <Stat label="Best score" value={`${progress.best_percentage}%`} />
          </StatRow>
          <StatRow>
            <Stat label="DS Blancs" value={progress.ds_blanc_exams} />
            <Stat label="DS Blanc attempts" value={progress.ds_blanc_attempts} />
            <Stat label="DS average" value={`${progress.average_ds_blanc_percentage}%`} />
            <Stat label="DS best" value={`${progress.best_ds_blanc_percentage}%`} />
          </StatRow>
        </>
      ) : (
        <EmptyState compact icon={TrendingUp} title="No progress data yet" description="Complete a QCM or a DS Blanc to see your statistics." />
      )}

      {provenance.length > 0 ? (
        <p className="text-[13px] text-ink-muted">
          Attempts by kind:{" "}
          {provenance
            .map((item) => `${item.label} ${(item.value ?? 0) + (item.ds ?? 0)}`)
            .join(" · ")}
          . Only official attempts count toward mastery and XP.
        </p>
      ) : null}

      <Card>
        <CardHeader title="XP and badges" />
        {xp ? (
          <div className="mt-3">
            <p className="text-sm text-ink-muted">
              <span className="text-2xl font-semibold tabular-nums text-ink">{xp.total_xp}</span> XP · Level{" "}
              <span className="font-semibold tabular-nums text-ink">{xp.level}</span>
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {xp.badges.length === 0 ? (
                <p className="text-sm text-ink-muted">No badges yet.</p>
              ) : (
                xp.badges.map((badge) => (
                  <Badge key={badge} tone={badge === "perfect_score" ? "warning" : "primary"}>
                    {badgeLabel(badge)}
                  </Badge>
                ))
              )}
            </div>
          </div>
        ) : (
          <p className="mt-3 text-sm text-ink-muted">No XP data yet.</p>
        )}
      </Card>

      <Card padding="none">
        <div className="p-5 pb-3">
          <CardHeader title="Quiz attempts" description="Newest first. DS Blanc results are listed in the DS Blanc tab." />
        </div>
        {error ? (
          <div className="px-5 pb-5">
            <Alert tone="danger">{error}</Alert>
          </div>
        ) : attempts === null ? (
          <div className="space-y-2 px-5 pb-5">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : attempts.length === 0 ? (
          <EmptyState compact icon={TrendingUp} title="No attempts yet" description="Submitted QCMs appear here." />
        ) : (
          <ul className="divide-y divide-line border-t border-line">
            {[...attempts]
              .sort((a, b) => b.id - a.id)
              .map((attempt) => (
                <li key={attempt.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium tabular-nums text-ink">
                      {attempt.score} / {attempt.total} ({attempt.percentage}%)
                    </span>
                    <AttemptBadge kind={attempt.attempt_kind} showUnknown />
                    {attempt.quiz_mode === "demo" && attempt.attempt_kind !== "demo" ? <Badge tone="warning">Demo content</Badge> : null}
                  </div>
                  <span className="text-[13px] text-ink-muted">
                    {formatShortDate(attempt.created_at)} · {attempt.xp} XP
                  </span>
                </li>
              ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
