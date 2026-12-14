export type Answers = Record<number, string>;

export function draftKey(examId: number, sessionId: number): string {
  return `studyforge:ds-draft:${examId}:${sessionId}`;
}

/** Reads a saved draft; anything malformed is ignored rather than trusted. */
export function loadDraft(examId: number, sessionId: number): Answers {
  try {
    const raw = window.localStorage.getItem(draftKey(examId, sessionId));
    if (!raw) {
      return {};
    }
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return {};
    }
    const answers: Answers = {};
    for (const [key, value] of Object.entries(parsed as Record<string, unknown>)) {
      const index = Number(key);
      if (Number.isInteger(index) && typeof value === "string") {
        answers[index] = value;
      }
    }
    return answers;
  } catch {
    return {};
  }
}

export function saveDraft(examId: number, sessionId: number, answers: Answers): void {
  try {
    window.localStorage.setItem(draftKey(examId, sessionId), JSON.stringify(answers));
  } catch {
    // Storage may be full or unavailable; the in-memory answers still work.
  }
}

export function clearDraft(examId: number, sessionId: number): void {
  try {
    window.localStorage.removeItem(draftKey(examId, sessionId));
  } catch {
    // ignore
  }
}

export function isAnswered(answers: Answers, index: number): boolean {
  return (answers[index] ?? "").trim().length > 0;
}
