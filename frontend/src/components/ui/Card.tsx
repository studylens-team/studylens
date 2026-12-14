import type { HTMLAttributes, ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

import { cn } from "./cn";

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  /** `compact` uses p-4 instead of p-5. Use `none` when the card manages its own padding. */
  padding?: "default" | "compact" | "none";
}

export function Card({ padding = "default", className, ...rest }: CardProps) {
  return (
    <div
      className={cn(
        "min-w-0 rounded-2xl border border-white bg-white/85 shadow-card backdrop-blur-sm",
        padding === "default" && "p-5",
        padding === "compact" && "p-4",
        className,
      )}
      {...rest}
    />
  );
}

export interface CardHeaderProps {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  /** Icon shown before the title. */
  icon?: LucideIcon;
  /** Heading level for the title (default h2). */
  as?: "h2" | "h3";
  className?: string;
}

export function CardHeader({ title, description, action, icon: Icon, as: Heading = "h2", className }: CardHeaderProps) {
  return (
    <div className={cn("flex items-start justify-between gap-3", className)}>
      <div className="flex min-w-0 items-start gap-3">
        {Icon ? <Icon aria-hidden="true" className="mt-0.5 h-6 w-6 shrink-0 text-navy-800" /> : null}
        <div className="min-w-0">
          <Heading className="text-[17px] font-bold leading-[24px] text-navy-950">{title}</Heading>
          {description ? <p className="mt-0.5 text-[13px] leading-[18px] text-ink-muted">{description}</p> : null}
        </div>
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}
