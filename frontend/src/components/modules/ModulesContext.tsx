import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { api } from "../../lib/api";
import type { Module } from "../../types";

export interface XpSummary {
  totalXp: number;
  level: number;
}

interface ModulesState {
  modules: Module[];
  /** True only until the first load settles. */
  loading: boolean;
  error: string | null;
  /** Reloads silently (keeps showing the current list). */
  reload: () => void;
  addModule: (module: Module) => void;
  /** Published by the dashboard once it has aggregated XP; shown in the shell footer. */
  xpSummary: XpSummary | null;
  setXpSummary: (summary: XpSummary | null) => void;
}

const ModulesContext = createContext<ModulesState | null>(null);

/** Single owner of the module list, shared by the shell, dashboard and modules page. */
export function ModulesProvider({ children }: { children: ReactNode }) {
  const [modules, setModules] = useState<Module[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [xpSummary, setXpSummary] = useState<XpSummary | null>(null);
  const [tick, setTick] = useState(0);
  const loadedRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    if (!loadedRef.current) {
      setLoading(true);
    }
    setError(null);
    api
      .listModules()
      .then((result) => {
        if (!cancelled) {
          loadedRef.current = true;
          setModules(result);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load modules");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [tick]);

  const reload = useCallback(() => setTick((value) => value + 1), []);
  const addModule = useCallback((module: Module) => setModules((current) => [module, ...current]), []);

  const value = useMemo(
    () => ({ modules, loading, error, reload, addModule, xpSummary, setXpSummary }),
    [modules, loading, error, reload, addModule, xpSummary],
  );
  return <ModulesContext.Provider value={value}>{children}</ModulesContext.Provider>;
}

export function useModules(): ModulesState {
  const ctx = useContext(ModulesContext);
  if (!ctx) {
    throw new Error("useModules must be used inside ModulesProvider");
  }
  return ctx;
}

/** Refreshes the list when a page mounts after the initial load (e.g. returning from a module). */
export function useRefreshOnMount() {
  const { reload, loading } = useModules();
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      if (!loading) {
        reload();
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
}
