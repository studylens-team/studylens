import { useEffect, useState } from "react";

import { api } from "../../lib/api";
import type {
  DashboardActivityItem,
  DashboardPlanSession,
  ExamRead,
  Module,
  ModuleProgress,
  ModuleXP,
  QuizAttemptRead,
} from "../../types";

export type ModuleStatField = "xp" | "progress" | "exams" | "attempts";

export interface ModuleStats {
  module: Module;
  xp: ModuleXP | null;
  progress: ModuleProgress | null;
  exams: ExamRead[];
  attempts: QuizAttemptRead[];
  unavailable: ModuleStatField[];
}

/**
 * Dashboard statistics for every module from ONE request (`GET /api/dashboard/`).
 * If the request fails nothing is faked: `failed` is set, the maps stay empty and
 * `error` carries the message so callers show an alert instead of zeros.
 */
export function useModuleStats(modules: Module[]) {
  const [statsByModule, setStatsByModule] = useState<Record<number, ModuleStats>>({});
  const [recentActivity, setRecentActivity] = useState<DashboardActivityItem[]>([]);
  const [todayPlan, setTodayPlan] = useState<DashboardPlanSession[]>([]);
  // The `modules` array the current data belongs to; avoids a one-render flash of empty data.
  const [settledFor, setSettledFor] = useState<Module[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [dismissed, setDismissed] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      if (modules.length === 0) {
        setStatsByModule({});
        setRecentActivity([]);
        setTodayPlan([]);
        setError(null);
        setFailed(false);
        setSettledFor(modules);
        return;
      }
      setError(null);
      setFailed(false);
      setDismissed(false);
      try {
        const dashboard = await api.getDashboard(localIsoDate());
        if (cancelled) {
          return;
        }
        const next: Record<number, ModuleStats> = {};
        for (const entry of dashboard.modules) {
          next[entry.module.id] = {
            module: entry.module,
            xp: entry.xp,
            progress: entry.progress,
            exams: entry.exams,
            attempts: entry.attempts,
            unavailable: [],
          };
        }
        setStatsByModule(next);
        setRecentActivity(dashboard.recent_activity);
        setTodayPlan(dashboard.today_plan);
      } catch (err) {
        if (!cancelled) {
          setStatsByModule({});
          setRecentActivity([]);
          setTodayPlan([]);
          setFailed(true);
          setError(
            `Statistics could not be loaded${err instanceof Error && err.message ? `: ${err.message}` : "."}`,
          );
        }
      } finally {
        if (!cancelled) {
          setSettledFor(modules);
        }
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [modules]);

  const loading = modules.length > 0 && settledFor !== modules;

  return {
    statsByModule,
    recentActivity,
    todayPlan,
    loading,
    failed,
    error: dismissed ? null : error,
    dismissError: () => setDismissed(true),
  };
}

/** Earliest upcoming (today or later) exam date per module, as `YYYY-MM-DD`. */
export function nextExamByModule(statsByModule: Record<number, ModuleStats>, todayIso: string): Map<number, string> {
  const result = new Map<number, string>();
  for (const stats of Object.values(statsByModule)) {
    for (const exam of stats.exams) {
      if (exam.exam_date >= todayIso) {
        const existing = result.get(stats.module.id);
        if (!existing || exam.exam_date < existing) {
          result.set(stats.module.id, exam.exam_date);
        }
      }
    }
  }
  return result;
}

/** Local `YYYY-MM-DD` (the original code used UTC, which flips the day near midnight). */
export function localIsoDate(date: Date = new Date()): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}
