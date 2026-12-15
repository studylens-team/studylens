import { describe, expect, it } from "vitest";

import { href, parseRoute, type Route } from "./router";

describe("router", () => {
  const routes: Route[] = [
    { name: "tutor" },
    { name: "glasses" },
    { name: "dashboard" },
    { name: "modules" },
    { name: "module", moduleId: 17, tab: "overview" },
    { name: "module", moduleId: 17, tab: "materials" },
    { name: "module", moduleId: 3, tab: "qcm" },
    { name: "module", moduleId: 3, tab: "progress" },
    { name: "exam", moduleId: 17, examId: 3 },
  ];

  it.each(routes)("round-trips %j", (route) => {
    expect(parseRoute(href(route))).toEqual(route);
  });

  it("defaults the tab to overview", () => {
    expect(parseRoute("#/modules/5")).toEqual({ name: "module", moduleId: 5, tab: "overview" });
    expect(parseRoute("#/modules/5/overview")).toEqual({ name: "module", moduleId: 5, tab: "overview" });
    expect(parseRoute("#/modules/5/")).toEqual({ name: "module", moduleId: 5, tab: "overview" });
  });

  it("parses every tab", () => {
    for (const tab of ["overview", "materials", "summary", "qcm", "exams", "planning", "progress"] as const) {
      expect(parseRoute(`#/modules/9/${tab}`)).toEqual({ name: "module", moduleId: 9, tab });
    }
  });

  it("parses the exam route", () => {
    expect(parseRoute("#/modules/17/exams/3")).toEqual({ name: "exam", moduleId: 17, examId: 3 });
  });

  it.each(["", "#", "#/", "#/unknown"])("opens the tutor for %j", (hash) => {
    expect(parseRoute(hash)).toEqual({ name: "tutor" });
  });

  it("parses the glasses and study space routes", () => {
    expect(parseRoute("#/glasses")).toEqual({ name: "glasses" });
    expect(parseRoute("#/study")).toEqual({ name: "dashboard" });
    expect(parseRoute("#/lunettes")).toEqual({ name: "glasses" });
    expect(parseRoute("#/espace")).toEqual({ name: "dashboard" });
  });

  it.each([
    "#/modules/abc",
    "#/modules/0",
    "#/modules/-2",
    "#/modules/1.5",
    "#/modules/5/nope",
    "#/modules/5/exams/abc",
    "#/modules/5/exams/3/extra",
    "#/modules/5/materials/9",
  ])("falls back to the dashboard for %j", (hash) => {
    expect(parseRoute(hash)).toEqual({ name: "dashboard" });
  });

  it("builds readable hrefs", () => {
    expect(href({ name: "tutor" })).toBe("#/");
    expect(href({ name: "glasses" })).toBe("#/glasses");
    expect(href({ name: "dashboard" })).toBe("#/study");
    expect(href({ name: "modules" })).toBe("#/modules");
    expect(href({ name: "module", moduleId: 17, tab: "overview" })).toBe("#/modules/17");
    expect(href({ name: "module", moduleId: 17, tab: "exams" })).toBe("#/modules/17/exams");
    expect(href({ name: "exam", moduleId: 17, examId: 3 })).toBe("#/modules/17/exams/3");
  });
});
