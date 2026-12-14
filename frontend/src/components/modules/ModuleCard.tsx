import type { ReactNode } from "react";
import { CalendarDays, Trophy, Zap } from "lucide-react";

import { countdownText } from "../../lib/format";
import { href } from "../../lib/router";
import type { Module } from "../../types";
import { ProgressBar, Skeleton, cn, focusRing } from "../ui";
import type { ModuleStats } from "./useModuleStats";

function Fact({ icon: Icon, children, muted = false }: { icon: typeof Zap; children: ReactNode; muted?: boolean }) {
  return (
    <li className={cn("flex min-w-0 items-center gap-2 text-[13px] leading-[18px]", muted ? "text-ink-faint" : "text-ink-muted")}>
      <Icon aria-hidden="true" className="h-4 w-4 shrink-0 text-ink-faint" />
      <span className="truncate">{children}</span>
    </li>
  );
}

export interface ModuleCardProps {
  module: Module;
  stats?: ModuleStats;
  statsLoading?: boolean;
  /** Earliest upcoming exam date (`YYYY-MM-DD`). */
  nextExam?: string;
}

export function ModuleCard({ module, stats, statsLoading = false, nextExam }: ModuleCardProps) {
  const mastery = Math.round(module.mastery_score * 100);
  const unavailable = stats?.unavailable ?? [];

  const xpText = unavailable.includes("xp")
    ? "XP indisponible"
    : stats?.xp
      ? `${stats.xp.total_xp} XP · Niveau ${stats.xp.level}`
      : "—";
  const scoreText = unavailable.includes("progress")
    ? "Stats QCM indisponibles"
    : stats?.progress
      ? `${stats.progress.quizzes} QCM · meilleur ${stats.progress.best_percentage}%`
      : "—";
  const examText = unavailable.includes("exams")
    ? "Dates indisponibles"
    : nextExam
      ? `Examen ${countdownText(nextExam).toLowerCase()}`
      : "Aucun examen prévu";

  return (
    <a
      href={href({ name: "module", moduleId: module.id, tab: "overview" })}
      className={cn(
        "block min-w-0 rounded-2xl border border-white bg-white/85 p-5 shadow-card backdrop-blur-sm transition duration-150 hover:-translate-y-0.5 hover:shadow-glow",
        focusRing,
      )}
    >
      <h3 className="truncate text-[16px] font-bold leading-[22px] text-navy-950">{module.title}</h3>
      <p className="mt-0.5 line-clamp-2 min-h-[36px] text-[13px] leading-[18px] text-ink-muted">
        {module.description || "Pas de description"}
      </p>
      <ProgressBar className="mt-3" value={mastery} label="Maîtrise" showValue />
      {stats ? (
        <ul className="mt-3 space-y-1.5">
          <Fact icon={Zap} muted={unavailable.includes("xp")}>
            {xpText}
          </Fact>
          <Fact icon={Trophy} muted={unavailable.includes("progress")}>
            {scoreText}
          </Fact>
          <Fact icon={CalendarDays} muted={!nextExam}>
            {examText}
          </Fact>
        </ul>
      ) : statsLoading ? (
        <div className="mt-3 space-y-2" aria-hidden="true">
          <Skeleton className="h-4 w-2/3" />
          <Skeleton className="h-4 w-1/2" />
          <Skeleton className="h-4 w-3/5" />
        </div>
      ) : (
        <p className="mt-3 text-[13px] text-ink-faint">Statistiques indisponibles</p>
      )}
    </a>
  );
}

export function ModuleCardSkeleton() {
  return (
    <div className="rounded-xl border border-line bg-surface p-4 shadow-xs" aria-hidden="true">
      <Skeleton className="h-5 w-1/2" />
      <Skeleton className="mt-2 h-4 w-3/4" />
      <Skeleton className="mt-5 h-1.5 w-full" />
      <div className="mt-4 space-y-2">
        <Skeleton className="h-4 w-2/3" />
        <Skeleton className="h-4 w-1/2" />
        <Skeleton className="h-4 w-3/5" />
      </div>
    </div>
  );
}
