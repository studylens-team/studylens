import { createContext, useCallback, useContext, useEffect, useMemo, useState, type Dispatch, type ReactNode, type SetStateAction } from "react";

import { api } from "../../lib/api";
import type {
  Document,
  DSBlancExamPublic,
  DSBlancResponse,
  ExamRead,
  Module,
  ModuleProgress,
  ModuleXP,
  QuizAttemptResponse,
  QuizGenerateResponse,
  SummaryResponse,
} from "../../types";
import { useGeneration, type GenerationState } from "./useGeneration";

export interface ModuleData {
  moduleId: number;
  module: Module;
  documents: Document[];
  setDocuments: Dispatch<SetStateAction<Document[]>>;
  progress: ModuleProgress | null;
  xp: ModuleXP | null;
  exams: ExamRead[];
  setExams: Dispatch<SetStateAction<ExamRead[]>>;
  dsBlancs: DSBlancExamPublic[];
  setDsBlancs: Dispatch<SetStateAction<DSBlancExamPublic[]>>;
  /** Re-fetches progress, XP and the module itself (after an assessment is submitted). */
  refreshStats: () => Promise<void>;
  /** Non-fatal load problem shown once at the top of the workspace. */
  warning: string | null;
  setWarning: (message: string | null) => void;
  /** AI generations are owned here so they survive tab switches. */
  summary: GenerationState<SummaryResponse>;
  quiz: GenerationState<QuizGenerateResponse>;
  dsGeneration: GenerationState<DSBlancResponse>;
  quizAttempt: QuizAttemptResponse | null;
  setQuizAttempt: (attempt: QuizAttemptResponse | null) => void;
  quizAnswers: Record<number, string>;
  setQuizAnswers: Dispatch<SetStateAction<Record<number, string>>>;
}

const ModuleDataContext = createContext<ModuleData | null>(null);

export function useModuleData(): ModuleData {
  const ctx = useContext(ModuleDataContext);
  if (!ctx) {
    throw new Error("useModuleData must be used inside ModuleDataProvider");
  }
  return ctx;
}

export interface ModuleDataProviderProps {
  moduleId: number;
  renderLoading: () => ReactNode;
  renderError: (message: string, retry: () => void) => ReactNode;
  children: ReactNode;
}

/** Loads the module and everything the tabs share once per module; renders children when ready. */
export function ModuleDataProvider({ moduleId, renderLoading, renderError, children }: ModuleDataProviderProps) {
  const [module, setModule] = useState<Module | null>(null);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [progress, setProgress] = useState<ModuleProgress | null>(null);
  const [xp, setXp] = useState<ModuleXP | null>(null);
  const [exams, setExams] = useState<ExamRead[]>([]);
  const [dsBlancs, setDsBlancs] = useState<DSBlancExamPublic[]>([]);
  const [loading, setLoading] = useState(true);
  const [fatalError, setFatalError] = useState<string | null>(null);
  const [warning, setWarning] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  const summary = useGeneration<SummaryResponse>();
  const quiz = useGeneration<QuizGenerateResponse>();
  const dsGeneration = useGeneration<DSBlancResponse>();
  const [quizAttempt, setQuizAttempt] = useState<QuizAttemptResponse | null>(null);
  const [quizAnswers, setQuizAnswers] = useState<Record<number, string>>({});

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setFatalError(null);
    setModule(null);

    async function load() {
      try {
        const loaded = await api.getModule(moduleId);
        if (!cancelled) {
          setModule(loaded);
        }
      } catch (error) {
        if (!cancelled) {
          setFatalError(error instanceof Error ? error.message : "Failed to load module");
          setLoading(false);
        }
        return;
      }

      const [documentsResult, progressResult, xpResult, examsResult, dsBlancsResult] = await Promise.allSettled([
        api.listModuleDocuments(moduleId),
        api.getModuleProgress(moduleId),
        api.getModuleXP(moduleId),
        api.listModuleExams(moduleId),
        api.listDSBlancs(moduleId),
      ]);
      if (cancelled) {
        return;
      }

      const warnings: string[] = [];
      if (documentsResult.status === "fulfilled") setDocuments(documentsResult.value);
      else warnings.push("documents");
      if (progressResult.status === "fulfilled") setProgress(progressResult.value);
      else warnings.push("progress");
      if (xpResult.status === "fulfilled") setXp(xpResult.value);
      else warnings.push("XP");
      if (examsResult.status === "fulfilled") setExams(examsResult.value);
      else warnings.push("exams");
      if (dsBlancsResult.status === "fulfilled") setDsBlancs(dsBlancsResult.value);
      else warnings.push("DS Blancs");
      setWarning(warnings.length > 0 ? `Some module data could not be loaded: ${warnings.join(", ")}.` : null);
      setLoading(false);
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [moduleId, reloadTick]);

  const refreshStats = useCallback(async () => {
    try {
      const [nextProgress, nextXp, nextModule] = await Promise.all([
        api.getModuleProgress(moduleId),
        api.getModuleXP(moduleId),
        api.getModule(moduleId),
      ]);
      setProgress(nextProgress);
      setXp(nextXp);
      setModule(nextModule);
    } catch (error) {
      setWarning(
        `Assessment was submitted, but the refreshed statistics could not be loaded. ${
          error instanceof Error ? error.message : ""
        }`.trim(),
      );
    }
  }, [moduleId]);

  const retry = useCallback(() => setReloadTick((tick) => tick + 1), []);

  const data = useMemo<ModuleData | null>(
    () =>
      module
        ? {
            moduleId,
            module,
            documents,
            setDocuments,
            progress,
            xp,
            exams,
            setExams,
            dsBlancs,
            setDsBlancs,
            refreshStats,
            warning,
            setWarning,
            summary,
            quiz,
            dsGeneration,
            quizAttempt,
            setQuizAttempt,
            quizAnswers,
            setQuizAnswers,
          }
        : null,
    [moduleId, module, documents, progress, xp, exams, dsBlancs, refreshStats, warning, summary, quiz, dsGeneration, quizAttempt, quizAnswers],
  );

  if (loading) {
    return <>{renderLoading()}</>;
  }
  if (fatalError || !data) {
    return <>{renderError(fatalError ?? "This module could not be loaded.", retry)}</>;
  }
  return <ModuleDataContext.Provider value={data}>{children}</ModuleDataContext.Provider>;
}
