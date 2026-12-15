import { useEffect, useRef } from "react";

/**
 * Calls `load` now and then every `ms` milliseconds while the page is visible.
 * A hidden tab makes no requests; when it comes back it loads at once, then resumes.
 * `load` may change between renders: the latest one is always called.
 */
export function usePolling(load: () => void, ms: number): void {
  const latest = useRef(load);
  latest.current = load;

  useEffect(() => {
    const run = () => {
      if (!document.hidden) latest.current();
    };
    run();
    const timer = window.setInterval(run, ms);
    const onVisible = () => {
      if (!document.hidden) latest.current();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [ms]);
}
