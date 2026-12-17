import { USER_ID } from "./api";

export type Concept = {
  concept: string;
  /** The concept in the tutor's language, for display; `concept` stays the stored key. */
  label?: string;
  status: "mastered" | "progress" | "gap" | "seen";
  streak?: number;
  progress?: number;
  module_id: number | null;
  last_detail: string;
  last_at: string;
  proofs: number;
  gaps: number;
  practice: number;
  coverage: number;
  sources: string[];
};

export type TraceStep = { tool: string; ms: number; ok: boolean; summary: string };
export type TraceTurn = {
  session_id: string;
  at: string;
  route: string;
  mode: string;
  decision: string;
  reply: string;
  total_ms: number;
  steps: TraceStep[];
};

export type SessionSummary = {
  session_id: string;
  source: string;
  at: string;
  concepts_worked: string[];
  errors: { concept: string; mistake: string; type: string }[];
  solved_alone: string[];
  lacunae: string[];
  next_step: string;
};

export type Overview = {
  student_id: string;
  stats: { xp: number; level: number; next_level_xp: number; streak_days: number; mastered: number; gaps: number; seen: number; progress?: number };
  concepts: Concept[];
  exams: { id: number; title: string; module: string; date: string; days: number }[];
  module: { id: number; title: string } | null;
  modules: { id: number; title: string }[];
  last_session: SessionSummary | null;
  trace: TraceTurn[];
  /** The tutor's language from the parent settings: "en" or "fr". */
  language?: string;
};

export type Card = { type: string; data: any } | null;

export type TalkReply = {
  reply: string;
  card: Card;
  suggestions: string[];
  decision?: string;
  blocked?: { reason: string; text: string } | null;
  agent?: string;
  overview: Overview;
};

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Error ${res.status}`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* keep the status */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const studentId = USER_ID;

export function talk(text: string): Promise<TalkReply> {
  return fetch("/api/talk", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ student_id: studentId, text }),
  }).then((r) => json<TalkReply>(r));
}

export function getOverview(): Promise<Overview> {
  return fetch(`/api/overview/${studentId}`).then((r) => json<Overview>(r));
}

export function uploadCourse(file: File, moduleId?: number): Promise<TalkReply> {
  const form = new FormData();
  form.append("student_id", studentId);
  if (moduleId) form.append("module_id", String(moduleId));
  form.append("file", file);
  return fetch("/api/talk/upload", { method: "POST", body: form }).then((r) => json<TalkReply>(r));
}

/* ---------- the glasses session, live ---------- */

export type PageLine = { text: string; struck: boolean };

export type LiveEvent = {
  seq: number;
  kind: "session_start" | "session_end" | "student" | "tutor" | "harness" | "photo_request" | "photo" | "page" | "error";
  at: string;
  elapsed: number;
  session_id: string;
  text?: string;
  tool?: string;
  caption?: string;
  error_type?: "inattention" | "habit" | "method";
  hints_given?: number;
  max_hints?: number;
  give_solution?: boolean;
  blocked?: { reason: string } | null;
  proactive?: boolean;
  detected?: { concept: string | null; mistake: string | null; step: string | null };
  concept?: string;
  decision?: string;
  reminder?: { concept: string; mistake: string; when: string; count: number };
  streak?: { streak: number; mastered: boolean; needed: number };
  picture?: string;
  lines?: PageLine[];
  summary?: SessionSummary & { errors: { concept: string; mistake: string; type: string }[] };
  source?: string;
};

export type LiveFeed = {
  active: boolean;
  replaying: boolean;
  session_id: string;
  source: string;
  seq: number;
  page: PageLine[];
  events: LiveEvent[];
  elapsed: number | null;
};

export function getLiveFeed(after = 0): Promise<LiveFeed> {
  return fetch(`/api/live/${studentId}/feed?after=${after}`).then((r) => json<LiveFeed>(r));
}

export function startReplay(speed = 1): Promise<{ started: boolean; session_id?: string }> {
  return fetch(`/api/live/${studentId}/replay?speed=${speed}`, { method: "POST" }).then((r) => json(r));
}

/** `concept` is the stored key; `label` names it in the tutor's language. */
export type ErrorItem = { concept: string; label?: string; mistake: string; session_id: string; at: string };
export type ErrorsByType = {
  by_type: { inattention: ErrorItem[]; habit: ErrorItem[]; method: ErrorItem[] };
  counts: { inattention: number; habit: number; method: number };
};

export function getErrors(): Promise<ErrorsByType> {
  return fetch(`/api/errors/${studentId}`).then((r) => json<ErrorsByType>(r));
}
