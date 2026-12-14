export function greeting(now: Date = new Date()): string {
  const hour = now.getHours();
  if (hour < 5) return "Good evening";
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

/** Parses a `YYYY-MM-DD` date as a local calendar date. */
export function parseLocalDate(iso: string): Date {
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  return new Date(year, (month || 1) - 1, day || 1);
}

export function daysUntil(iso: string, now: Date = new Date()): number {
  const target = parseLocalDate(iso);
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  return Math.round((target.getTime() - today.getTime()) / 86_400_000);
}

/** "Today", "Tomorrow", "in 12 days"; past dates read "N days ago". */
export function countdownText(iso: string, now: Date = new Date()): string {
  const days = daysUntil(iso, now);
  if (days === 0) return "Aujourd'hui";
  if (days === 1) return "Demain";
  if (days > 1) return `dans ${days} jours`;
  if (days === -1) return "Hier";
  return `il y a ${-days} jours`;
}

export function formatShortDate(iso: string): string {
  return parseLocalDate(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" });
}
