import { useEffect, useState } from "react";

/**
 * Whole seconds left on a server-authoritative clock.
 *
 * `secondsRemaining` comes from the session payload and `fetchedAt` is the local
 * `Date.now()` taken when that payload arrived. The server's `deadline_at` /
 * `started_at` strings are naive UTC and are intentionally never parsed.
 * Returns `null` while there is no running clock. Re-renders once per second.
 */
export function useServerCountdown(secondsRemaining: number | null, fetchedAt: number): number | null {
  const [, setTick] = useState(0);
  const deadline = secondsRemaining === null ? null : fetchedAt + secondsRemaining * 1000;

  useEffect(() => {
    if (deadline === null) {
      return;
    }
    setTick((tick) => tick + 1);
    const interval = window.setInterval(() => setTick((tick) => tick + 1), 1000);
    return () => window.clearInterval(interval);
  }, [deadline]);

  if (deadline === null) {
    return null;
  }
  return Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
}

export function formatClock(totalSeconds: number): string {
  const seconds = Math.max(0, Math.floor(totalSeconds));
  const minutes = Math.floor(seconds / 60);
  return `${String(minutes).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}
