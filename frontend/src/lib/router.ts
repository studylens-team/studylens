import { useMemo, useSyncExternalStore } from "react";

export const MODULE_TABS = ["overview", "materials", "summary", "qcm", "exams", "planning", "progress"] as const;
export type ModuleTab = (typeof MODULE_TABS)[number];

export type Route =
  | { name: "tutor" }
  | { name: "glasses" }
  | { name: "dashboard" }
  | { name: "modules" }
  | { name: "module"; moduleId: number; tab: ModuleTab }
  | { name: "exam"; moduleId: number; examId: number };

const DASHBOARD: Route = { name: "dashboard" };
const TUTOR: Route = { name: "tutor" };

function parseId(segment: string | undefined): number | null {
  if (!segment || !/^\d+$/.test(segment)) {
    return null;
  }
  const value = Number(segment);
  return Number.isSafeInteger(value) && value > 0 ? value : null;
}

function isTab(segment: string): segment is ModuleTab {
  return (MODULE_TABS as readonly string[]).includes(segment);
}

/** Parses a location hash such as `#/modules/17/exams/3`. Anything unrecognised resolves to the dashboard. */
export function parseRoute(hash: string): Route {
  const path = hash.replace(/^#/, "").split(/[?]/)[0];
  const segments = path.split("/").filter(Boolean);

  if (segments.length === 0) {
    return TUTOR;
  }
  // "lunettes" and "espace" are the French paths from the hackathon; old links keep working.
  if (segments[0] === "glasses" || segments[0] === "lunettes") {
    return { name: "glasses" };
  }
  if (segments[0] === "study" || segments[0] === "espace") {
    return DASHBOARD;
  }
  if (segments[0] !== "modules") {
    return TUTOR;
  }
  if (segments.length === 1) {
    return { name: "modules" };
  }

  const moduleId = parseId(segments[1]);
  if (moduleId === null) {
    return DASHBOARD;
  }
  if (segments.length === 2) {
    return { name: "module", moduleId, tab: "overview" };
  }
  if (segments.length === 3) {
    return isTab(segments[2]) ? { name: "module", moduleId, tab: segments[2] } : DASHBOARD;
  }
  if (segments.length === 4 && segments[2] === "exams") {
    const examId = parseId(segments[3]);
    return examId === null ? DASHBOARD : { name: "exam", moduleId, examId };
  }
  return DASHBOARD;
}

export function href(route: Route): string {
  switch (route.name) {
    case "tutor":
      return "#/";
    case "glasses":
      return "#/glasses";
    case "dashboard":
      return "#/study";
    case "modules":
      return "#/modules";
    case "module":
      return route.tab === "overview" ? `#/modules/${route.moduleId}` : `#/modules/${route.moduleId}/${route.tab}`;
    case "exam":
      return `#/modules/${route.moduleId}/exams/${route.examId}`;
  }
}

export function navigate(route: Route): void {
  const next = href(route);
  if (window.location.hash !== next) {
    window.location.hash = next;
  }
}

function subscribe(callback: () => void): () => void {
  window.addEventListener("hashchange", callback);
  return () => window.removeEventListener("hashchange", callback);
}

function getHash(): string {
  return window.location.hash;
}

/** Current route, re-rendering on `hashchange`. */
export function useRoute(): Route {
  const hash = useSyncExternalStore(subscribe, getHash, () => "");
  return useMemo(() => parseRoute(hash), [hash]);
}
