import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

import { cn } from "./cn";
import { Skeleton } from "./Skeleton";

export type StatDecor = "wave" | "bars" | "star" | "flame";

export interface StatProps {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon?: LucideIcon;
  /** Soft illustration in the corner. */
  decor?: StatDecor;
  /** Icon colour classes (default navy). */
  iconClassName?: string;
  /** Renders a skeleton in place of the value. */
  loading?: boolean;
  className?: string;
}

function Decor({ kind }: { kind: StatDecor }) {
  const common = "pointer-events-none absolute bottom-0 right-0";
  switch (kind) {
    case "wave":
      return (
        <svg aria-hidden="true" viewBox="0 0 140 70" className={cn(common, "h-[70px] w-[140px]")}>
          <defs>
            <linearGradient id="sd-wave" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#A6E1FA" stopOpacity="0.9" />
              <stop offset="1" stopColor="#DCF1FD" stopOpacity="0.2" />
            </linearGradient>
          </defs>
          <path d="M0 70 C25 62 35 48 58 50 C78 52 82 30 104 28 C122 26 128 10 140 6 L140 70 Z" fill="url(#sd-wave)" />
          <path d="M20 70 C45 64 60 58 84 56 C108 54 120 42 140 38 L140 70 Z" fill="#A6E1FA" opacity="0.35" />
        </svg>
      );
    case "bars":
      return (
        <svg aria-hidden="true" viewBox="0 0 120 64" className={cn(common, "mb-3 mr-4 h-[56px] w-[105px]")}>
          {[14, 22, 32, 44, 58].map((h, i) => (
            <rect key={i} x={8 + i * 22} y={64 - h} width="13" height={h} rx="4" fill="#0E6BA8" opacity={0.18 + i * 0.16} />
          ))}
        </svg>
      );
    case "star":
      return (
        <svg aria-hidden="true" viewBox="0 0 64 64" className={cn(common, "mb-4 mr-5 h-14 w-14")}>
          <path d="M32 4l8.6 17.4 19.2 2.8-13.9 13.5 3.3 19.1L32 47.8 14.8 56.8l3.3-19.1L4.2 24.2l19.2-2.8z" fill="#A6E1FA" />
          <path d="M32 4l8.6 17.4 19.2 2.8-13.9 13.5 3.3 19.1L32 47.8z" fill="#0E6BA8" opacity="0.35" />
        </svg>
      );
    case "flame":
      return (
        <svg aria-hidden="true" viewBox="0 0 64 80" className={cn(common, "mb-2 mr-4 h-[72px] w-[58px]")}>
          <path d="M32 2c4 14 22 22 22 44a22 22 0 01-44 0c0-12 7-18 10-26 3 8 6 10 8 10-2-10 0-20 4-28z" fill="#A6E1FA" opacity="0.7" />
          <path d="M32 40c3 6 10 9 10 18a10 10 0 01-20 0c0-6 4-9 6-14 1 3 3 4 4 4-1-3 0-6 0-8z" fill="#DCF1FD" />
        </svg>
      );
  }
}

/** A single metric, as its own soft card. Compose several inside a StatRow. */
export function Stat({ label, value, hint, icon: Icon, decor, iconClassName, loading = false, className }: StatProps) {
  return (
    <div
      className={cn(
        "relative min-w-0 overflow-hidden rounded-2xl border border-white bg-white/85 p-5 shadow-card backdrop-blur-sm",
        className,
      )}
    >
      {decor ? <Decor kind={decor} /> : null}
      <div className="relative flex items-start gap-3">
        {Icon ? <Icon aria-hidden="true" className={cn("mt-0.5 h-7 w-7 shrink-0", iconClassName ?? "text-navy-600")} /> : null}
        <div className="min-w-0">
          <dt className="truncate text-[14px] font-semibold text-navy-950">{label}</dt>
          <dd className="mt-1">
            {loading ? (
              <Skeleton className="h-8 w-16" />
            ) : (
              <div className="truncate text-[28px] font-extrabold tabular-nums leading-9 text-navy-950">{value}</div>
            )}
            {hint && !loading ? <p className="text-[13px] font-medium leading-[18px] text-ink-muted">{hint}</p> : null}
          </dd>
        </div>
      </div>
    </div>
  );
}

/** A responsive row of stat cards. */
export function StatRow({ children, className }: { children: ReactNode; className?: string }) {
  return <dl className={cn("grid grid-cols-2 gap-4 lg:grid-cols-4", className)}>{children}</dl>;
}
