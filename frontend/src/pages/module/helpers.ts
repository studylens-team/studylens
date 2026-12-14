import { localIsoDate } from "../../components/modules";
import type { ExamRead } from "../../types";

const BADGE_LABELS: Record<string, string> = {
  first_quiz_completed: "First quiz completed",
  first_ds_blanc_completed: "First DS Blanc completed",
  perfect_score: "Perfect score",
};

export function badgeLabel(badge: string): string {
  if (BADGE_LABELS[badge]) {
    return BADGE_LABELS[badge];
  }
  const words = badge.replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** Earliest exam dated today or later. */
export function nextUpcomingExam(exams: ExamRead[]): ExamRead | null {
  const today = localIsoDate();
  const upcoming = exams.filter((exam) => exam.exam_date.slice(0, 10) >= today);
  upcoming.sort((a, b) => a.exam_date.localeCompare(b.exam_date));
  return upcoming[0] ?? null;
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
