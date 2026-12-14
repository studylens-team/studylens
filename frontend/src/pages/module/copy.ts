export const DEMO_HELPER =
  "Showing sample content that was not generated from your course. Demo activity does not count toward mastery or XP.";
export const GENERATING_HELPER =
  "Generating from your course material. This usually takes about 5–10 seconds; the server stops the request after 150 seconds. Keep this tab open.";
export const NEEDS_DOCUMENTS_HELPER = "Upload a course PDF in Materials to enable AI generation.";

export function questionCountLabel(count: number): string {
  return `${count} ${count === 1 ? "question" : "questions"}`;
}
