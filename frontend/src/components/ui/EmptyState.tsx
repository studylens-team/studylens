import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

import { cn } from "./cn";

export interface EmptyStateProps {
  icon?: LucideIcon;
  title: string;
  description?: ReactNode;
  action?: ReactNode;
  /** Tighter padding for small slots inside a card. */
  compact?: boolean;
  className?: string;
}

export function EmptyState({ icon: Icon, title, description, action, compact = false, className }: EmptyStateProps) {
  return (
    <div className={cn("flex flex-col items-center text-center", compact ? "px-2 py-4" : "px-4 py-10", className)}>
      {Icon ? (
        <span className="relative mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-gradient-to-br from-primary-100 to-white text-navy-800 shadow-[inset_0_0_0_1px_rgb(166_225_250/0.6)]">
          <span aria-hidden="true" className="absolute -inset-3 -z-10 rounded-full bg-primary-200/30 blur-xl" />
          <Icon aria-hidden="true" className="h-7 w-7" />
        </span>
      ) : null}
      <p className="text-[15px] font-bold text-navy-950">{title}</p>
      {description ? <p className="mt-1 max-w-sm text-[13px] leading-[18px] text-ink-muted">{description}</p> : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}
