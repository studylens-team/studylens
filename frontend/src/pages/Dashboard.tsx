import { useEffect, useMemo, useState } from "react";
import { Activity, ArrowRight, BookOpen, Box, Glasses, Mic, CalendarClock, CalendarDays, Flame, GraduationCap, ListChecks, Plus, Target } from "lucide-react";

import { PageHeader } from "../components/layout";
import {
  ModuleCard,
  ModuleCardSkeleton,
  NewModuleDialog,
  localIsoDate,
  nextExamByModule,
  useModuleStats,
  useModules,
  useRefreshOnMount,
  type ModuleStats,
} from "../components/modules";
import {
  Alert,
  AttemptBadge,
  Button,
  ButtonLink,
  Card,
  CardHeader,
  EmptyState,
  Skeleton,
  Stat,
  StatRow,
} from "../components/ui";
import { countdownText, formatShortDate } from "../lib/format";
import { href } from "../lib/router";
import { ErrorGrid } from "../components/ErrorGrid";
import { getErrors, getOverview, type ErrorsByType, type SessionSummary } from "../lib/platform";
import { activityMeta, formatHours } from "../lib/studyPlan";
import type { DashboardActivityItem, DashboardPlanSession, QuizAttemptRead } from "../types";

const DASHBOARD_MODULE_LIMIT = 6;
const XP_PER_LEVEL = 50;

interface UpcomingExam {
  key: string;
  moduleId: number;
  moduleTitle: string;
  examTitle: string;
  examDate: string;
}

function computeStreak(attempts: QuizAttemptRead[]): number {
  // Demo attempts are never real study activity.
  const studiedDays = new Set(
    attempts.filter((attempt) => attempt.attempt_kind !== "demo").map((attempt) => new Date(attempt.created_at).toDateString()),
  );
  let streak = 0;
  const cursor = new Date();
  if (!studiedDays.has(cursor.toDateString())) {
    cursor.setDate(cursor.getDate() - 1);
  }
  while (studiedDays.has(cursor.toDateString())) {
    streak += 1;
    cursor.setDate(cursor.getDate() - 1);
  }
  return streak;
}

interface DayBucket {
  label: string;
  count: number;
  isToday: boolean;
}

function weeklyBuckets(attempts: QuizAttemptRead[]): DayBucket[] {
  const counts = new Map<string, number>();
  for (const attempt of attempts) {
    if (attempt.attempt_kind === "demo") continue;
    const key = new Date(attempt.created_at).toDateString();
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  const buckets: DayBucket[] = [];
  for (let offset = 6; offset >= 0; offset -= 1) {
    const day = new Date();
    day.setDate(day.getDate() - offset);
    buckets.push({
      label: day.toLocaleDateString("fr-FR", { weekday: "short" }),
      count: counts.get(day.toDateString()) ?? 0,
      isToday: offset === 0,
    });
  }
  return buckets;
}

function UpcomingExamsCard({
  loading,
  exams,
  unavailable,
}: {
  loading: boolean;
  exams: UpcomingExam[];
  unavailable: boolean;
}) {
  return (
    <Card padding="compact">
      <CardHeader icon={CalendarClock} title="Examens à venir" />
      <div className="mt-3">
        {loading ? (
          <div className="space-y-3" aria-hidden="true">
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
          </div>
        ) : exams.length === 0 ? (
          <EmptyState
            compact
            icon={CalendarClock}
            title={unavailable ? "Dates d'examen indisponibles" : "Aucun examen prévu"}
            description={
              unavailable
                ? "Certaines dates n'ont pas pu être chargées."
                : "Dis au tuteur « j'ai un examen le … » : il apparaîtra ici."
            }
          />
        ) : (
          <>
            <ul className="divide-y divide-line">
              {exams.slice(0, 5).map((exam) => (
                <li key={exam.key} className="flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0">
                  <div className="min-w-0">
                    <a
                      href={href({ name: "module", moduleId: exam.moduleId, tab: "planning" })}
                      className="block truncate text-sm font-medium text-ink hover:text-primary-700"
                    >
                      {exam.examTitle}
                    </a>
                    <p className="truncate text-[13px] text-ink-muted">
                      {exam.moduleTitle} · {formatShortDate(exam.examDate)}
                    </p>
                  </div>
                  <span className="shrink-0 text-[13px] font-medium tabular-nums text-ink">
                    {countdownText(exam.examDate)}
                  </span>
                </li>
              ))}
            </ul>
            {unavailable ? <p className="mt-3 text-xs text-warning-800">Certaines dates n'ont pas pu être chargées.</p> : null}
          </>
        )}
      </div>
    </Card>
  );
}

function WeeklyActivityCard({
  loading,
  buckets,
  unavailable,
}: {
  loading: boolean;
  buckets: DayBucket[];
  unavailable: boolean;
}) {
  const max = Math.max(1, ...buckets.map((bucket) => bucket.count));
  const total = buckets.reduce((sum, bucket) => sum + bucket.count, 0);
  return (
    <Card padding="compact">
      <CardHeader icon={Activity} title="Activité de la semaine" description="QCM faits ces 7 derniers jours" />
      <div className="mt-4">
        {loading ? (
          <Skeleton className="h-24 w-full" />
        ) : (
          <>
            <div
              role="img"
              aria-label={`Quiz attempts per day: ${buckets.map((bucket) => `${bucket.label} ${bucket.count}`).join(", ")}`}
              className="flex h-24 items-end gap-2"
            >
              {buckets.map((bucket, index) => (
                <div key={index} className="flex h-full min-w-0 flex-1 items-end">
                  <div
                    title={`${bucket.label}: ${bucket.count}`}
                    className={bucket.count > 0 ? "w-full rounded-sm bg-accent-500" : "w-full rounded-sm bg-subtle"}
                    style={{ height: bucket.count > 0 ? `${Math.max(12, (bucket.count / max) * 100)}%` : "4px" }}
                  />
                </div>
              ))}
            </div>
            <div aria-hidden="true" className="mt-2 flex gap-2">
              {buckets.map((bucket, index) => (
                <span
                  key={index}
                  className={
                    bucket.isToday
                      ? "min-w-0 flex-1 truncate text-center text-xs font-medium text-ink"
                      : "min-w-0 flex-1 truncate text-center text-xs font-medium text-ink-faint"
                  }
                >
                  {bucket.label}
                </span>
              ))}
            </div>
            {total === 0 ? (
              <p className="mt-3 text-[13px] text-ink-muted">Aucun QCM cette semaine.</p>
            ) : null}
            {unavailable ? <p className="mt-2 text-xs text-warning-800">Activité en partie indisponible.</p> : null}
          </>
        )}
      </div>
    </Card>
  );
}

function TodayPlanCard({
  loading,
  sessions,
  unavailable,
  hasUpcomingExam,
}: {
  loading: boolean;
  sessions: DashboardPlanSession[];
  unavailable: boolean;
  hasUpcomingExam: boolean;
}) {
  return (
    <Card className="order-1 min-w-0">
      <CardHeader icon={ListChecks} title="Planning du jour" description="Construit à partir de ton prochain examen, lacunes d'abord." />
      <div className="mt-3">
        {loading ? (
          <div className="space-y-3" aria-hidden="true">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        ) : sessions.length === 0 ? (
          <EmptyState
            compact
            icon={ListChecks}
            title={unavailable ? "Planning indisponible" : "Aucune séance prévue aujourd'hui"}
            description={
              unavailable
                ? "Le planning n'a pas pu être chargé."
                : hasUpcomingExam
                  ? "Rien de prévu aujourd'hui. Ouvre l'onglet Planning d'un module pour le plan complet."
                  : "Donne une date d'examen au tuteur pour avoir un planning quotidien."
            }
          />
        ) : (
          <ul className="divide-y divide-line">
            {sessions.map((session, index) => {
              const meta = activityMeta(session.activity);
              const Icon = meta.icon;
              return (
                <li key={`${session.module_id}-${index}`}>
                  <a
                    href={href({ name: "module", moduleId: session.module_id, tab: meta.tab })}
                    className="flex items-start gap-3 py-3 first:pt-0 last:pb-0 hover:text-primary-700"
                  >
                    <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary-50 text-primary-700">
                      <Icon aria-hidden="true" className="h-4 w-4" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium text-ink">
                        {meta.label}: {session.topic}
                      </span>
                      <span className="block truncate text-[13px] text-ink-muted">
                        {session.module_title} · {session.reason}
                      </span>
                    </span>
                    <span className="shrink-0 text-[13px] font-medium tabular-nums text-ink">
                      {formatHours(session.hours)}
                    </span>
                  </a>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </Card>
  );
}

function RecentActivityCard({
  loading,
  items,
  unavailable,
}: {
  loading: boolean;
  items: DashboardActivityItem[];
  unavailable: boolean;
}) {
  return (
    <Card padding="compact">
      <CardHeader icon={Activity} title="Activité récente" />
      <div className="mt-3">
        {loading ? (
          <div className="space-y-3" aria-hidden="true">
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
          </div>
        ) : items.length === 0 ? (
          <EmptyState
            compact
            icon={Activity}
            title={unavailable ? "Activité indisponible" : "Pas encore d'activité"}
            description={
              unavailable ? "L'activité n'a pas pu être chargée." : "Tes QCM et DS Blancs terminés apparaissent ici."
            }
          />
        ) : (
          <ul className="divide-y divide-line">
            {items.slice(0, 6).map((item, index) => (
              <li key={`${item.kind}-${item.submitted_at}-${index}`} className="flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0">
                <div className="min-w-0">
                  <a
                    href={href({ name: "module", moduleId: item.module_id, tab: item.kind === "ds_blanc" ? "exams" : "progress" })}
                    className="block truncate text-sm font-medium text-ink hover:text-primary-700"
                  >
                    {item.module_title}
                    <span className="font-normal text-ink-muted"> · {item.kind === "ds_blanc" ? "DS Blanc" : "QCM"}</span>
                  </a>
                  <p className="text-[13px] tabular-nums text-ink-muted">
                    {item.percentage === null ? "En attente de correction" : `${item.score}/${item.possible} (${item.percentage}%)`} ·{" "}
                    {new Date(item.submitted_at).toLocaleDateString("fr-FR")}
                  </p>
                </div>
                <AttemptBadge kind={item.attempt_kind} showUnknown />
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}

function DashboardSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading dashboard">
      <div className="space-y-2">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-5 w-40" />
      </div>
      <Skeleton className="h-24 w-full rounded-xl" />
      <div className="grid gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <Skeleton className="h-40 w-full rounded-xl" />
          <div className="grid gap-4 sm:grid-cols-2">
            <ModuleCardSkeleton />
            <ModuleCardSkeleton />
          </div>
        </div>
        <div className="space-y-6">
          <Skeleton className="h-48 w-full rounded-xl" />
          <Skeleton className="h-40 w-full rounded-xl" />
        </div>
      </div>
    </div>
  );
}

/** What the glasses saw, sorted for the parent and the teacher (refreshes by itself). */
function GlassesErrors() {
  const [data, setData] = useState<ErrorsByType | null>(null);
  const [last, setLast] = useState<SessionSummary | null>(null);
  useEffect(() => {
    let stop = false;
    const load = () => {
      getErrors().then((d) => !stop && setData(d)).catch(() => undefined);
      getOverview().then((o) => !stop && setLast(o.last_session)).catch(() => undefined);
    };
    load();
    const t = window.setInterval(load, 3000);
    return () => {
      stop = true;
      window.clearInterval(t);
    };
  }, []);
  if (!data) return null;
  const total = data.counts.inattention + data.counts.habit + data.counts.method;
  return (
    <section aria-labelledby="glasses-errors" className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 id="glasses-errors" className="flex items-center gap-2 text-[18px] font-bold text-navy-950">
            <Glasses aria-hidden="true" className="h-5 w-5 text-navy-600" /> Erreurs vues par les lunettes
          </h2>
          <p className="text-[13px] text-ink-faint">
            {total} erreur{total > 1 ? "s" : ""}, rangées toutes seules en inattention, habitude et méthode. Le parent et le prof voient la même chose.
          </p>
        </div>
        <a href={href({ name: "glasses" })} className="inline-flex items-center gap-1.5 text-[13px] font-bold text-navy-800 hover:underline">
          Séance en direct <ArrowRight aria-hidden="true" className="h-4 w-4" />
        </a>
      </div>
      <ErrorGrid byType={data.by_type} />
      {last ? (
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2 rounded-2xl border border-line bg-subtle px-5 py-3 text-[13px]">
          <span className="font-bold text-navy-950">Dernière séance</span>
          <span className="text-ink-muted">
            Réussi seul : <b className="text-navy-900">{last.solved_alone.join(", ") || "rien"}</b>
          </span>
          <span className="text-ink-muted">
            Lacunes : <b className="text-warning-800">{last.lacunae.join(", ") || "aucune"}</b>
          </span>
          <span className="font-semibold text-navy-800">→ {last.next_step}</span>
        </div>
      ) : null}
    </section>
  );
}

export default function Dashboard() {
  const { modules, loading, error, reload, addModule, setXpSummary } = useModules();
  useRefreshOnMount();
  const {
    statsByModule,
    recentActivity,
    todayPlan,
    loading: statsLoading,
    failed: statsFailed,
    error: statsError,
    dismissError,
  } = useModuleStats(modules);
  const [dialogOpen, setDialogOpen] = useState(false);

  const statList: ModuleStats[] = useMemo(() => Object.values(statsByModule), [statsByModule]);
  const initialStatsLoading = statsLoading && statList.length === 0;

  const todayIso = localIsoDate();
  const nextExam = useMemo(() => nextExamByModule(statsByModule, todayIso), [statsByModule, todayIso]);

  const upcomingExams: UpcomingExam[] = useMemo(
    () =>
      statList
        .flatMap((stats) =>
          stats.exams.map((exam) => ({
            key: `${stats.module.id}-${exam.id}`,
            moduleId: stats.module.id,
            moduleTitle: stats.module.title,
            examTitle: exam.title,
            examDate: exam.exam_date,
          })),
        )
        .filter((exam) => exam.examDate >= todayIso)
        .sort((a, b) => a.examDate.localeCompare(b.examDate)),
    [statList, todayIso],
  );

  const allAttempts = useMemo(() => statList.flatMap((stats) => stats.attempts), [statList]);
  const [platform, setPlatform] = useState<{ xp: number; streak_days: number } | null>(null);
  useEffect(() => {
    let stop = false;
    const load = () => getOverview().then((o) => !stop && setPlatform(o.stats)).catch(() => undefined);
    load();
    const t = window.setInterval(load, 3000);
    return () => {
      stop = true;
      window.clearInterval(t);
    };
  }, []);
  // One XP and one streak for the whole platform (glasses + QCM + DS), from the shared memory.
  const studyStreak = Math.max(useMemo(() => computeStreak(allAttempts), [allAttempts]), platform?.streak_days ?? 0);
  const buckets = useMemo(() => weeklyBuckets(allAttempts), [allAttempts]);

  const attemptsUnavailable = statsFailed || statList.some((stats) => stats.unavailable.includes("attempts"));
  const examsUnavailable = statsFailed || statList.some((stats) => stats.unavailable.includes("exams"));
  const xpUnavailable = statsFailed || statList.some((stats) => stats.unavailable.includes("xp"));

  const forgeXp = statList.reduce((sum, stats) => sum + (stats.xp?.total_xp ?? 0), 0);
  const totalXp = platform ? Math.max(platform.xp, forgeXp) : forgeXp;
  const level = Math.floor(totalXp / XP_PER_LEVEL) + 1;

  useEffect(() => {
    if (!statsLoading && statList.length > 0 && !xpUnavailable) {
      setXpSummary({ totalXp, level });
    }
  }, [statsLoading, statList.length, xpUnavailable, totalXp, level, setXpSummary]);

  const averageMastery =
    modules.length === 0
      ? null
      : Math.round((modules.reduce((sum, module) => sum + module.mastery_score, 0) / modules.length) * 100);

  if (loading) {
    return <DashboardSkeleton />;
  }

  if (error && modules.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader icon={GraduationCap} title="Espace académique" />
        <Alert
          tone="danger"
          action={
            <Button size="sm" variant="secondary" onClick={reload}>
              Réessayer
            </Button>
          }
        >
          {error}
        </Alert>
      </div>
    );
  }

  const newModuleButton = (
    <Button icon={Plus} onClick={() => setDialogOpen(true)}>
      Nouveau module
    </Button>
  );
  const shownModules = modules.slice(0, DASHBOARD_MODULE_LIMIT);

  return (
    <div className="space-y-6">
      <PageHeader
        icon={GraduationCap}
        title="Espace académique"
        description={
          <span className="inline-flex items-center gap-2">
            <CalendarDays aria-hidden="true" className="h-4 w-4 text-navy-600" />
            {new Date().toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" })}
          </span>
        }
        actions={newModuleButton}
      />

      {statsError ? (
        <Alert tone="warning" onDismiss={dismissError}>
          {statsError}
        </Alert>
      ) : null}

      <StatRow>
        <Stat label="Modules" icon={Box} decor="wave" value={modules.length} />
        <Stat
          label="Maîtrise moyenne"
          icon={Target}
          decor="bars"
          value={averageMastery === null ? "—" : `${averageMastery}%`}
        />
        <Stat
          label="XP & niveau"
          icon={GraduationCap}
          decor="star"
          loading={initialStatsLoading}
          value={xpUnavailable ? "—" : totalXp}
          hint={xpUnavailable ? "XP en partie indisponible" : `Niveau ${level}`}
        />
        <Stat
          label="Série de jours"
          icon={Flame}
          iconClassName="text-warning-600"
          decor="flame"
          loading={initialStatsLoading}
          value={attemptsUnavailable ? "—" : studyStreak}
          hint={
            attemptsUnavailable
              ? "Activité en partie indisponible"
              : studyStreak >= 2 // French: 0 and 1 take the singular
                ? "jours"
                : "jour"
          }
        />
      </StatRow>

      <a
        href={href({ name: "tutor" })}
        className="group relative flex items-center gap-5 overflow-hidden rounded-2xl bg-gradient-to-r from-navy-950 via-navy-900 to-navy-800 px-6 py-5 text-white shadow-glow"
      >
        <span aria-hidden="true" className="absolute -right-10 -top-16 h-48 w-48 rounded-full bg-navy-600/40 blur-2xl" />
        <span className="relative flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-[conic-gradient(from_180deg,#0E6BA8,#0A2472,#001C55,#0E6BA8)] ring-4 ring-white/10">
          <Mic aria-hidden="true" className="h-6 w-6" />
        </span>
        <span className="relative min-w-0 flex-1">
          <span className="block text-[17px] font-bold">Tout se fait en parlant</span>
          <span className="block text-[13.5px] text-navy-200">
            Examens, cours, QCM, révisions : dis-le au tuteur, ta progression se met à jour toute seule.
          </span>
        </span>
        <span className="relative hidden items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-[14px] font-bold text-navy-900 transition group-hover:translate-x-0.5 sm:inline-flex">
          <Glasses aria-hidden="true" className="h-4 w-4" /> Parler au tuteur <ArrowRight aria-hidden="true" className="h-4 w-4" />
        </span>
      </a>

      <GlassesErrors />

      {/* Two columns from xl; below that a single column where exams and weekly
          activity come before the module grid (display:contents + order). */}
      <div className="grid gap-6 xl:grid-cols-3">
        <div className="contents xl:col-span-2 xl:block xl:min-w-0 xl:space-y-6">
          <TodayPlanCard
            loading={initialStatsLoading}
            sessions={todayPlan}
            unavailable={statsFailed}
            hasUpcomingExam={upcomingExams.length > 0}
          />

          <section aria-labelledby="dashboard-modules" className="order-4 min-w-0 space-y-3">
            <div className="flex items-center justify-between gap-3">
              <h2 id="dashboard-modules" className="flex items-center gap-3 text-[17px] font-bold leading-7 text-navy-950">
                <BookOpen aria-hidden="true" className="h-6 w-6 text-navy-800" />
                Modules
              </h2>
              {modules.length > 0 ? (
                <ButtonLink href={href({ name: "modules" })} variant="ghost" size="sm">
                  Tout voir ({modules.length})
                </ButtonLink>
              ) : null}
            </div>
            {modules.length === 0 ? (
              <Card>
                <EmptyState
                  icon={BookOpen}
                  title="Aucun module pour l'instant"
                  description="Crée ton premier module, ou dis au tuteur « crée le module Algèbre », puis dépose ton cours."
                  action={newModuleButton}
                />
              </Card>
            ) : (
              <ul className="grid gap-4 sm:grid-cols-2">
                {shownModules.map((module) => (
                  <li key={module.id} className="min-w-0">
                    <ModuleCard
                      module={module}
                      stats={statsByModule[module.id]}
                      statsLoading={statsLoading}
                      nextExam={nextExam.get(module.id)}
                    />
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        <div className="contents xl:block xl:min-w-0 xl:space-y-6">
          <div className="order-2 min-w-0">
            <UpcomingExamsCard loading={initialStatsLoading} exams={upcomingExams} unavailable={examsUnavailable} />
          </div>
          <div className="order-3 min-w-0">
            <WeeklyActivityCard loading={initialStatsLoading} buckets={buckets} unavailable={attemptsUnavailable} />
          </div>
          <div className="order-5 min-w-0">
            <RecentActivityCard loading={initialStatsLoading} items={recentActivity} unavailable={statsFailed} />
          </div>
        </div>
      </div>

      <NewModuleDialog open={dialogOpen} onClose={() => setDialogOpen(false)} onCreated={addModule} />
    </div>
  );
}
