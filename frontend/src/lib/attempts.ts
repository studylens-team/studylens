import type { DSBlancAttemptResponse } from "../types";

/** One-sentence explanation of whether an attempt counts toward mastery and XP. */
export function attemptCountingNote(attempt: DSBlancAttemptResponse): string {
  switch (attempt.attempt_kind) {
    case "official":
      return attempt.xp > 0
        ? `+${attempt.xp} XP — this is your official attempt and counts toward mastery.`
        : "This is your official attempt; it counts toward mastery (no XP for this score).";
    case "late":
      return "Submitted after the time limit (including the 2-minute grace period): corrected for feedback, but it does not count toward mastery or XP.";
    case "practice":
      return `Practice attempt${attempt.is_late ? " (submitted late)" : ""}: corrected for learning; only your first attempt at this exam counts toward mastery and XP.`;
    case "demo":
      return "Demo attempt: sample content for trying the app; it does not count toward mastery or XP.";
    default:
      // Legacy attempt with no recorded provenance: describe only what the server says.
      return attempt.counts_toward_progress === true
        ? "No provenance was recorded for this earlier attempt; it counts toward mastery."
        : "No provenance was recorded for this earlier attempt; it does not count toward mastery or XP.";
  }
}

export function sourcesLabel(sources: Array<{ document: string | null; page: number | null }>): string {
  return sources.map((source) => `${source.document ?? "unknown"} p. ${source.page ?? "?"}`).join(", ");
}
