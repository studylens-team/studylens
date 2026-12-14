import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

export interface PageHeaderProps {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  /** Large icon before the title. */
  icon?: LucideIcon;
}

export function PageHeader({ title, description, actions, icon: Icon }: PageHeaderProps) {
  return (
    <header className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex min-w-0 items-center gap-4">
        {Icon ? <Icon aria-hidden="true" className="h-12 w-12 shrink-0 text-navy-900" strokeWidth={1.8} /> : null}
        <div className="min-w-0">
          <h1 className="text-[28px] font-extrabold leading-9 tracking-tight text-navy-950 sm:text-[32px]">{title}</h1>
          {description ? <div className="mt-1 text-[15px] font-medium text-ink-muted">{description}</div> : null}
        </div>
      </div>
      {actions ? <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}
