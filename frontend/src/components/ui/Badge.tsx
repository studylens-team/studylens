import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

import type { AttemptKind } from "../../types";
import { cn } from "./cn";

export type BadgeTone = "neutral" | "primary" | "success" | "warning" | "danger";

const tones: Record<BadgeTone, { box: string; dot: string }> = {
  neutral: { box: "bg-subtle text-ink-muted ring-line", dot: "bg-ink-faint" },
  primary: { box: "bg-primary-50 text-primary-700 ring-primary-100", dot: "bg-primary-500" },
  success: { box: "bg-accent-600 text-white ring-accent-600", dot: "bg-white" },
  warning: { box: "bg-warning-50 text-warning-800 ring-warning-200", dot: "bg-warning-600" },
  danger: { box: "bg-danger-50 text-danger-700 ring-danger-200", dot: "bg-danger-600" },
};

export interface BadgeProps {
  tone?: BadgeTone;
  /** Small colored dot before the label. */
  dot?: boolean;
  icon?: LucideIcon;
  className?: string;
  children: ReactNode;
}

export function Badge({ tone = "neutral", dot = false, icon: Icon, className, children }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset",
        tones[tone].box,
        className,
      )}
    >
      {dot ? <span aria-hidden="true" className={cn("h-1.5 w-1.5 rounded-full", tones[tone].dot)} /> : null}
      {Icon ? <Icon aria-hidden="true" className="h-3 w-3" /> : null}
      {children}
    </span>
  );
}

export type AttemptBadgeKind = AttemptKind | "pending_review";

const attemptMap: Record<AttemptBadgeKind, { tone: BadgeTone; label: string }> = {
  official: { tone: "success", label: "Official" },
  practice: { tone: "neutral", label: "Practice" },
  late: { tone: "warning", label: "Late" },
  demo: { tone: "warning", label: "Demo" },
  pending_review: { tone: "warning", label: "Pending review" },
};

/**
 * Labels an attempt in words: Official, Practice, Late, Demo or Pending review.
 * Renders nothing for an unknown kind unless `showUnknown` is set (then "Unknown", for attempts without provenance).
 */
export function AttemptBadge({
  kind,
  className,
  showUnknown = false,
}: {
  kind: AttemptBadgeKind | null | undefined;
  className?: string;
  showUnknown?: boolean;
}) {
  if (!kind || !(kind in attemptMap)) {
    return showUnknown ? (
      <Badge tone="neutral" dot className={className}>
        Unknown
      </Badge>
    ) : null;
  }
  const { tone, label } = attemptMap[kind];
  return (
    <Badge tone={tone} dot className={className}>
      {label}
    </Badge>
  );
}
