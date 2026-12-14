import { Compass, Repeat, Zap } from "lucide-react";

import type { ErrorItem } from "../lib/platform";

export const ERROR_KINDS = {
  inattention: {
    label: "Inattention",
    long: "Étourderie : un calcul, un signe oublié",
    icon: Zap,
    chip: "bg-warning-50 text-warning-800 ring-1 ring-warning-200",
    solid: "bg-warning-600",
    soft: "bg-warning-50",
    text: "text-warning-800",
  },
  habit: {
    label: "Habitude",
    long: "Le même piège qu'une séance d'avant",
    icon: Repeat,
    chip: "bg-danger-50 text-danger-700 ring-1 ring-danger-200",
    solid: "bg-danger-600",
    soft: "bg-danger-50",
    text: "text-danger-700",
  },
  method: {
    label: "Méthode",
    long: "La démarche elle-même est à revoir",
    icon: Compass,
    chip: "bg-primary-100 text-navy-800 ring-1 ring-navy-200",
    solid: "bg-navy-600",
    soft: "bg-primary-50",
    text: "text-navy-800",
  },
} as const;

export type ErrorKind = keyof typeof ERROR_KINDS;
export const ERROR_ORDER: ErrorKind[] = ["inattention", "habit", "method"];

function when(at: string): string {
  const d = new Date(at);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleString("fr-FR", { weekday: "short", hour: "2-digit", minute: "2-digit" });
}

/** The error grid for parents and teachers: every mistake the glasses saw, sorted by kind. */
export function ErrorGrid({ byType, limit = 4 }: { byType: Record<ErrorKind, ErrorItem[]>; limit?: number }) {
  return (
    <div className="grid gap-4 md:grid-cols-3">
      {ERROR_ORDER.map((k) => {
        const s = ERROR_KINDS[k];
        const items = byType[k] || [];
        return (
          <div key={k} className="flex flex-col rounded-2xl border border-line bg-white p-4 shadow-card">
            <div className="flex items-center gap-3">
              <span className={"flex h-10 w-10 items-center justify-center rounded-xl text-white " + s.solid}>
                <s.icon className="h-5 w-5" aria-hidden="true" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-[15px] font-bold text-navy-950">{s.label}</p>
                <p className="truncate text-[12px] text-ink-faint">{s.long}</p>
              </div>
              <span className="text-3xl font-extrabold text-navy-950">{items.length}</span>
            </div>
            <ul className="mt-3 space-y-2">
              {items.length === 0 ? <li className="text-[13px] text-ink-faint">Aucune pour l'instant.</li> : null}
              {items.slice(0, limit).map((e, i) => (
                <li key={i} className={"rounded-xl px-3 py-2 " + s.soft}>
                  <p className={"text-[13px] font-semibold leading-snug " + s.text}>{e.mistake}</p>
                  <p className="mt-0.5 text-[11.5px] text-ink-faint">
                    {e.concept} · {when(e.at)}
                  </p>
                </li>
              ))}
            </ul>
          </div>
        );
      })}
    </div>
  );
}
