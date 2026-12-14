import { BookOpen, ClipboardCheck, ListChecks, RotateCcw, Timer, type LucideIcon } from "lucide-react";

import type { ModuleTab } from "./router";
import type { StudyActivity } from "../types";

export const ACTIVITY_META: Record<StudyActivity, { label: string; icon: LucideIcon; tab: ModuleTab }> = {
  learn: { label: "Apprendre", icon: BookOpen, tab: "summary" },
  practice: { label: "S'entraîner", icon: ListChecks, tab: "qcm" },
  review: { label: "Réviser", icon: RotateCcw, tab: "summary" },
  final_review: { label: "Révision finale", icon: ClipboardCheck, tab: "planning" },
  mock_exam: { label: "DS Blanc", icon: Timer, tab: "exams" },
};

export function activityMeta(activity: string | undefined) {
  return ACTIVITY_META[(activity ?? "learn") as StudyActivity] ?? ACTIVITY_META.learn;
}

export const SOURCE_LABELS: Record<string, string> = {
  listed: "Choisi par toi",
  ds_blanc: "Raté au DS Blanc",
  quiz: "Raté au QCM",
  module: "Notion du module",
};

/** "1 h", "0.5 h", "1.25 h" */
export function formatHours(hours: number): string {
  return `${Number(hours.toFixed(2))} h`;
}
