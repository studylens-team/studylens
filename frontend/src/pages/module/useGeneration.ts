import { useCallback, useEffect, useRef, useState } from "react";

export interface GenerationState<R> {
  result: R | null;
  setResult: (value: R | null) => void;
  busy: boolean;
  error: string | null;
  notice: string | null;
  clearMessages: () => void;
  /** Runs one request at a time; ignored while another is in flight. */
  run: (
    request: (signal: AbortSignal) => Promise<R>,
    messages: { fallback: string; cancelled: string },
    onSuccess?: (result: R) => void,
  ) => Promise<void>;
  cancel: () => void;
}

/**
 * Lives in the module provider so a generation keeps running (and its result survives)
 * when the student switches tabs. Aborted when the workspace unmounts.
 */
export function useGeneration<R>(): GenerationState<R> {
  const [result, setResult] = useState<R | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  const run = useCallback<GenerationState<R>["run"]>(async (request, messages, onSuccess) => {
    if (abortRef.current) {
      return;
    }
    const controller = new AbortController();
    abortRef.current = controller;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const value = await request(controller.signal);
      setResult(value);
      onSuccess?.(value);
    } catch (err) {
      if (controller.signal.aborted) {
        setNotice(messages.cancelled);
      } else {
        setError(err instanceof Error ? err.message : messages.fallback);
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setBusy(false);
    }
  }, []);

  const cancel = useCallback(() => abortRef.current?.abort(), []);
  const clearMessages = useCallback(() => {
    setError(null);
    setNotice(null);
  }, []);

  return { result, setResult, busy, error, notice, clearMessages, run, cancel };
}
