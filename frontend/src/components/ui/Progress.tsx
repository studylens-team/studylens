import { cn } from "./cn";

function clamp(value: number): number {
  return Number.isFinite(value) ? Math.min(100, Math.max(0, value)) : 0;
}

export interface ProgressBarProps {
  /** 0-100. */
  value: number;
  /** Visible label; also used as the accessible name. */
  label?: string;
  /** Show the rounded percentage on the right. */
  showValue?: boolean;
  /** Accessible name when no visible label is given. */
  "aria-label"?: string;
  className?: string;
}

export function ProgressBar({ value, label, showValue = false, className, "aria-label": ariaLabel }: ProgressBarProps) {
  const pct = clamp(value);
  return (
    <div className={cn("min-w-0", className)}>
      {label || showValue ? (
        <div className="mb-1.5 flex items-center justify-between gap-2 text-xs font-medium text-ink-faint">
          <span className="truncate">{label}</span>
          {showValue ? <span className="tabular-nums text-ink-muted">{Math.round(pct)}%</span> : null}
        </div>
      ) : null}
      <div
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(pct)}
        aria-label={label ?? ariaLabel ?? "Progress"}
        className="h-1.5 w-full overflow-hidden rounded-full bg-subtle"
      >
        <div className="h-full rounded-full bg-accent-500 transition-[width] duration-200" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export interface ProgressRingProps {
  /** 0-100. */
  value: number;
  size?: number;
  strokeWidth?: number;
  /** Accessible name, e.g. "Mastery". */
  label?: string;
  className?: string;
}

export function ProgressRing({ value, size = 48, strokeWidth = 4, label = "Progress", className }: ProgressRingProps) {
  const pct = clamp(value);
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  return (
    <div
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(pct)}
      aria-label={label}
      className={cn("relative inline-flex shrink-0 items-center justify-center", className)}
      style={{ width: size, height: size }}
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" strokeWidth={strokeWidth} className="stroke-subtle" />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - pct / 100)}
          className="stroke-accent-500 transition-[stroke-dashoffset] duration-200"
        />
      </svg>
      <span className="absolute text-xs font-semibold tabular-nums text-ink">{Math.round(pct)}%</span>
    </div>
  );
}
