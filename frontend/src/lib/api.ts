import type {
  DashboardResponse,
  Document,
  ExamCreateInput,
  ExamRead,
  Module,
  ModuleCreateInput,
  ModuleProgress,
  ModuleXP,
  QuizAnswerItem,
  QuizAttemptRead,
  QuizAttemptResponse,
  QuizGenerateResponse,
  StudyPlan,
  StudyPlanGenerateRequest,
  SummaryResponse,
  DSBlancGenerateRequest,
  DSBlancResponse,
  DSBlancExamPublic,
  DSBlancAnswerItem,
  DSBlancAttemptResponse,
  DSBlancActiveSession,
  DSBlancSession,
} from "../types";

const API_BASE = "/api";
// One student across the glasses and the platform (same id as the glasses app).
export const USER_ID = "s1";

function formatErrorDetail(detail: unknown, fallback: string): string {
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (typeof item === "string") {
          return item;
        }
        if (item && typeof item === "object") {
          const record = item as { loc?: unknown; msg?: unknown; message?: unknown };
          const location = Array.isArray(record.loc)
            ? record.loc.filter((part) => part !== "body").join(".")
            : "";
          const message =
            typeof record.msg === "string"
              ? record.msg
              : typeof record.message === "string"
                ? record.message
                : JSON.stringify(item);
          return location ? `${location}: ${message}` : message;
        }
        return String(item);
      })
      .filter(Boolean);
    if (messages.length > 0) {
      return messages.join("; ");
    }
  }

  if (detail && typeof detail === "object") {
    const record = detail as { detail?: unknown; message?: unknown };
    if (typeof record.detail === "string" && record.detail.trim()) {
      return record.detail;
    }
    if (typeof record.message === "string" && record.message.trim()) {
      return record.message;
    }
  }

  return fallback;
}

async function readError(response: Response, fallback: string): Promise<string> {
  const error = await response.json().catch(() => null);
  if (error && typeof error === "object") {
    return formatErrorDetail(
      (error as { detail?: unknown }).detail,
      `${fallback} (HTTP ${response.status})`,
    );
  }
  return `${fallback} (HTTP ${response.status})`;
}

/** Error for a non-2xx API response; callers branch on `status` instead of message text. */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const AI_REQUEST_TIMEOUT_MS = 160_000;
const AI_REQUEST_TIMEOUT_SECONDS = AI_REQUEST_TIMEOUT_MS / 1000;

function isAbortError(error: unknown): boolean {
  return (
    typeof error === "object" &&
    error !== null &&
    "name" in error &&
    (error as { name?: unknown }).name === "AbortError"
  );
}

function abortError(message: string): Error {
  const error = new Error(message);
  error.name = "AbortError";
  return error;
}

async function fetchOrThrow(input: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(input, init);
  } catch (error) {
    if (isAbortError(error)) {
      throw error;
    }
    throw new Error(
      "Cannot reach the StudyLens server. Check that the API server is running and try again.",
    );
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const headers = new Headers(options?.headers);
  if (!headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  headers.set("X-User-Id", USER_ID);

  const response = await fetchOrThrow(`${API_BASE}${path}`, {
    ...options,
    headers,
    body: options?.body ? String(options.body) : undefined,
  });

  if (!response.ok) {
    throw new ApiError(response.status, await readError(response, "Request failed"));
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

async function aiRequest<T>(
  path: string,
  options: RequestInit,
  signal?: AbortSignal,
): Promise<T> {
  const controller = new AbortController();
  let timedOut = false;

  const timeoutId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, AI_REQUEST_TIMEOUT_MS);

  const abortFromCaller = () => controller.abort();
  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener("abort", abortFromCaller, { once: true });
    }
  }

  try {
    return await request<T>(path, { ...options, signal: controller.signal });
  } catch (error) {
    if (isAbortError(error)) {
      if (timedOut) {
        throw abortError(
          `The AI request did not finish within ${AI_REQUEST_TIMEOUT_SECONDS} seconds and was cancelled in the browser. Wait a moment before retrying so the server can finish.`,
        );
      }
      throw abortError("The AI request was cancelled.");
    }
    throw error;
  } finally {
    clearTimeout(timeoutId);
    signal?.removeEventListener("abort", abortFromCaller);
  }
}

async function uploadDocument(moduleId: number, file: File): Promise<unknown> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetchOrThrow(`${API_BASE}/modules/${moduleId}/documents/`, {
    method: "POST",
    headers: {
      "X-User-Id": USER_ID,
    },
    body: formData,
  });

  if (!response.ok) {
    throw new Error(await readError(response, "Upload failed"));
  }

  return response.json();
}

export const api = {
  createModule: (input: ModuleCreateInput) =>
    request<Module>("/modules/", {
      method: "POST",
      body: JSON.stringify(input),
    }),
  listModules: () => request<Module[]>("/modules/"),
  getModule: (id: number) => request<Module>(`/modules/${id}`),
  updateModule: (id: number, input: Partial<ModuleCreateInput>) =>
    request<Module>(`/modules/${id}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    }),
  deleteModule: (id: number) =>
    request<void>(`/modules/${id}`, { method: "DELETE" }),
  listModuleDocuments: (moduleId: number) =>
    request<Document[]>(`/modules/${moduleId}/documents/`),
  uploadDocument: (moduleId: number, file: File) => uploadDocument(moduleId, file),
  generateSummary: (moduleId: number, signal?: AbortSignal) =>
    aiRequest<SummaryResponse>(`/modules/${moduleId}/summaries/`, { method: "POST" }, signal),
  generateQuiz: (moduleId: number, signal?: AbortSignal) =>
    aiRequest<QuizGenerateResponse>(`/modules/${moduleId}/quizzes/`, { method: "POST" }, signal),
  submitQuizAnswers: (moduleId: number, quizId: number, answers: QuizAnswerItem[]) =>
    request<QuizAttemptResponse>(`/modules/${moduleId}/quizzes/${quizId}/attempts/`, {
      method: "POST",
      body: JSON.stringify({ answers }),
    }),
  generateDSBlanc: (moduleId: number, body: DSBlancGenerateRequest, signal?: AbortSignal) =>
    aiRequest<DSBlancResponse>(
      `/modules/${moduleId}/exams/generate/`,
      {
        method: "POST",
        body: JSON.stringify(body),
      },
      signal,
    ),
  listDSBlancs: (moduleId: number) =>
    request<DSBlancExamPublic[]>(`/modules/${moduleId}/ds-blancs/`),
  getDSBlanc: (moduleId: number, examId: number) =>
    request<DSBlancExamPublic>(`/modules/${moduleId}/ds-blancs/${examId}`),
  /** The latest submitted attempt, or null when this DS Blanc was never submitted (204). */
  getLatestDSBlancAttempt: async (moduleId: number, examId: number): Promise<DSBlancAttemptResponse | null> =>
    (await request<DSBlancAttemptResponse | undefined>(`/modules/${moduleId}/ds-blancs/${examId}/attempts/latest/`)) ?? null,
  startDSBlancSession: (moduleId: number, examId: number) =>
    request<DSBlancSession>(`/modules/${moduleId}/ds-blancs/${examId}/sessions/`, {
      method: "POST",
    }),
  getActiveDSBlancSession: (moduleId: number, examId: number) =>
    request<DSBlancActiveSession>(`/modules/${moduleId}/ds-blancs/${examId}/sessions/active/`),
  submitDSBlanc: (moduleId: number, examId: number, answers: DSBlancAnswerItem[]) =>
    request<DSBlancAttemptResponse>(`/modules/${moduleId}/ds-blancs/${examId}/attempts/`, {
      method: "POST",
      body: JSON.stringify({ answers }),
    }),
  listModuleExams: (moduleId: number) =>
    request<ExamRead[]>(`/modules/${moduleId}/exams/`),
  createModuleExam: (moduleId: number, body: ExamCreateInput) =>
    request<ExamRead>(`/modules/${moduleId}/exams/`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  deleteModuleExam: (moduleId: number, examId: number) =>
    request<void>(`/modules/${moduleId}/exams/${examId}`, { method: "DELETE" }),
  generateStudyPlan: (moduleId: number, body: StudyPlanGenerateRequest) =>
    request<StudyPlan>(`/modules/${moduleId}/study-plan/`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listModuleAttempts: (moduleId: number) =>
    request<QuizAttemptRead[]>(`/modules/${moduleId}/attempts/`),
  getModuleProgress: (moduleId: number) =>
    request<ModuleProgress>(`/modules/${moduleId}/progress/`),
  getModuleXP: (moduleId: number) =>
    request<ModuleXP>(`/modules/${moduleId}/xp/`),
  getDashboard: (today: string) =>
    request<DashboardResponse>(`/dashboard/?today=${encodeURIComponent(today)}`),
};
