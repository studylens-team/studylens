import type { ReactNode } from "react";

import { Alert, Badge, Spinner } from "./ui";

export { Spinner };

export function ErrorBanner({ message, onDismiss }: { message: string; onDismiss?: () => void }) {
  return (
    <Alert tone="danger" onDismiss={onDismiss} dismissLabel="Dismiss error">
      {message}
    </Alert>
  );
}

export function NoticeBanner({ children }: { children: ReactNode }) {
  return <Alert tone="success">{children}</Alert>;
}

export function ModeBadge({ mode, label }: { mode: string; label?: string }) {
  const isDemo = mode === "demo";
  const isGenerated = mode === "generated";
  return (
    <Badge tone={isDemo ? "warning" : isGenerated ? "success" : "neutral"} dot>
      {label ?? (isDemo ? "Demo mode" : isGenerated ? "AI-generated" : "Mode unknown")}
    </Badge>
  );
}

export function ModeNote({ mode }: { mode: string }) {
  if (mode === "demo") {
    return (
      <p className="text-xs text-warning-800">
        Sample content — this output was not generated from your uploaded course material.
      </p>
    );
  }
  if (mode === "generated") {
    return <p className="text-xs text-accent-700">Generated from your uploaded course material.</p>;
  }
  return (
    <p className="text-xs text-ink-muted">
      The generation mode for this output could not be verified. Treat it as unverified content.
    </p>
  );
}
