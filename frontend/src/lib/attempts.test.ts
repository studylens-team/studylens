import { describe, expect, it } from "vitest";

import type { DSBlancAttemptResponse } from "../types";
import { attemptCountingNote, sourcesLabel } from "./attempts";

function attempt(fields: Partial<DSBlancAttemptResponse>): DSBlancAttemptResponse {
  return { attempt_kind: null, xp: 0, is_late: false, ...fields } as DSBlancAttemptResponse;
}

describe("whether an attempt counts", () => {
  it("shows the XP of an official attempt, or says the score earned none", () => {
    expect(attemptCountingNote(attempt({ attempt_kind: "official", xp: 40 }))).toMatch(/^\+40 XP/);
    expect(attemptCountingNote(attempt({ attempt_kind: "official", xp: 0 }))).toMatch(/no XP for this score/);
  });

  it("says late and demo attempts do not count", () => {
    expect(attemptCountingNote(attempt({ attempt_kind: "late" }))).toMatch(/does not count/);
    expect(attemptCountingNote(attempt({ attempt_kind: "demo" }))).toMatch(/does not count/);
  });

  it("marks a practice attempt sent late", () => {
    expect(attemptCountingNote(attempt({ attempt_kind: "practice" }))).toMatch(/^Practice attempt:/);
    expect(attemptCountingNote(attempt({ attempt_kind: "practice", is_late: true }))).toMatch(/\(submitted late\)/);
  });

  it("goes by the server for an older attempt with no kind", () => {
    expect(attemptCountingNote(attempt({ counts_toward_progress: true }))).toMatch(/it counts toward mastery/);
    expect(attemptCountingNote(attempt({}))).toMatch(/does not count/);
  });
});

describe("course sources", () => {
  it("names the document and page, with placeholders when missing", () => {
    expect(sourcesLabel([{ document: "cours.pdf", page: 3 }, { document: null, page: null }])).toBe("cours.pdf p. 3, unknown p. ?");
    expect(sourcesLabel([])).toBe("");
  });
});
