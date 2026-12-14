import type { ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Info, OctagonAlert, X } from "lucide-react";

import { cn } from "./cn";
import { IconButton } from "./Button";

export type AlertTone = "info" | "success" | "warning" | "danger";

const tones = {
  info: { box: "border-primary-100 bg-primary-50 text-ink", icon: "text-primary-600", Icon: Info },
  success: { box: "border-accent-100 bg-accent-50 text-ink", icon: "text-accent-600", Icon: CheckCircle2 },
  warning: { box: "border-warning-200 bg-warning-50 text-warning-800", icon: "text-warning-600", Icon: AlertTriangle },
  danger: { box: "border-danger-200 bg-danger-50 text-danger-700", icon: "text-danger-600", Icon: OctagonAlert },
} as const;

export interface AlertProps {
  tone?: AlertTone;
  title?: string;
  children?: ReactNode;
  onDismiss?: () => void;
  dismissLabel?: string;
  /** Inline action, e.g. a Retry button. */
  action?: ReactNode;
  className?: string;
}

export function Alert({ tone = "info", title, children, onDismiss, dismissLabel = "Dismiss", action, className }: AlertProps) {
  const { box, icon, Icon } = tones[tone];
  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={cn("flex items-start gap-3 rounded-lg border p-3.5 text-sm", box, className)}
    >
      <Icon aria-hidden="true" className={cn("mt-0.5 h-4 w-4 shrink-0", icon)} />
      <div className="min-w-0 flex-1">
        {title ? <p className="font-semibold">{title}</p> : null}
        {children ? <div className={cn("whitespace-pre-wrap break-words", title && "mt-0.5")}>{children}</div> : null}
        {action ? <div className="mt-2">{action}</div> : null}
      </div>
      {onDismiss ? (
        <IconButton aria-label={dismissLabel} icon={X} size="sm" onClick={onDismiss} className="-my-1 -mr-1.5" />
      ) : null}
    </div>
  );
}
