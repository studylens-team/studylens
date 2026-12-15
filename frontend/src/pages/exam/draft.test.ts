import { afterEach, describe, expect, it, vi } from "vitest";

import { clearDraft, draftKey, isAnswered, loadDraft, saveDraft } from "./draft";

afterEach(() => {
  window.localStorage.clear();
  vi.restoreAllMocks();
});

describe("exam drafts on this device", () => {
  it("saves, reloads and clears the answers of one session", () => {
    saveDraft(7, 1, { 0: "B", 2: "B0 = E0/c" });
    expect(loadDraft(7, 1)).toEqual({ 0: "B", 2: "B0 = E0/c" });
    expect(loadDraft(7, 2)).toEqual({});
    clearDraft(7, 1);
    expect(loadDraft(7, 1)).toEqual({});
  });

  it.each(["not json", "[1, 2]", "null", '"text"'])("ignores a damaged draft: %s", (raw) => {
    window.localStorage.setItem(draftKey(7, 1), raw);
    expect(loadDraft(7, 1)).toEqual({});
  });

  it("keeps only text answers under whole-number keys", () => {
    window.localStorage.setItem(draftKey(7, 1), JSON.stringify({ 0: "ok", 1: 42, x: "no", "1.5": "no" }));
    expect(loadDraft(7, 1)).toEqual({ 0: "ok" });
  });

  it("keeps working when storage is full", () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("full", "QuotaExceededError");
    });
    expect(() => saveDraft(7, 1, { 0: "B" })).not.toThrow();
  });

  it("counts an answer only when it has more than spaces", () => {
    expect(isAnswered({ 0: "  ", 1: "x" }, 0)).toBe(false);
    expect(isAnswered({ 0: "  ", 1: "x" }, 1)).toBe(true);
    expect(isAnswered({}, 3)).toBe(false);
  });
});
