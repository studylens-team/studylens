import { describe, expect, it } from "vitest";

import { countdownText, daysUntil, formatShortDate, greeting, parseLocalDate } from "./format";
import { formatClock } from "./useServerCountdown";

const NOON_DEC_15 = new Date(2026, 11, 15, 12, 0);

describe("dates", () => {
  it("reads YYYY-MM-DD as a local day, ignoring any time part", () => {
    const day = parseLocalDate("2026-12-20T23:59:00Z");
    expect([day.getFullYear(), day.getMonth(), day.getDate()]).toEqual([2026, 11, 20]);
  });

  it("counts whole days from today, whatever the hour", () => {
    expect(daysUntil("2026-12-15", NOON_DEC_15)).toBe(0);
    expect(daysUntil("2027-01-01", NOON_DEC_15)).toBe(17);
    expect(daysUntil("2026-12-10", new Date(2026, 11, 15, 23, 59))).toBe(-5);
  });

  it.each([
    ["2026-12-15", "Today"],
    ["2026-12-16", "Tomorrow"],
    ["2026-12-27", "in 12 days"],
    ["2026-12-14", "Yesterday"],
    ["2026-12-01", "14 days ago"],
  ])("says %s as %s", (iso, text) => {
    expect(countdownText(iso, NOON_DEC_15)).toBe(text);
  });

  it("writes short dates in English", () => {
    expect(formatShortDate("2026-12-20")).toBe("Dec 20, 2026");
  });

  it.each([
    [3, "Good evening"],
    [9, "Good morning"],
    [14, "Good afternoon"],
    [21, "Good evening"],
  ])("greets at %i h with %s", (hour, text) => {
    expect(greeting(new Date(2026, 11, 15, hour))).toBe(text);
  });
});

describe("exam clock", () => {
  it.each([
    [0, "00:00"],
    [59, "00:59"],
    [61, "01:01"],
    [5400, "90:00"],
    [-3, "00:00"],
    [65.7, "01:05"],
  ])("shows %s seconds as %s", (seconds, text) => {
    expect(formatClock(seconds)).toBe(text);
  });
});
