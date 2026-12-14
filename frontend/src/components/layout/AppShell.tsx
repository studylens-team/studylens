import { useEffect, useRef, useState, type MouseEvent, type ReactNode } from "react";
import { ArrowLeft, BookOpen, ChevronDown, Glasses, LayoutGrid, Menu, MessageCircle, X, type LucideIcon } from "lucide-react";

import { href, type Route } from "../../lib/router";
import { useModules } from "../modules/ModulesContext";
import { IconButton, cn, focusRing, useFocusTrap, useScrollLock } from "../ui";

const MAX_QUICK_MODULES = 6;

function masteryDot(percent: number): { className: string; label: string } {
  if (percent >= 70) return { className: "bg-accent-500", label: "strong mastery" };
  if (percent >= 40) return { className: "bg-warning-600", label: "moderate mastery" };
  return { className: "bg-line-strong", label: "low mastery" };
}

function NavLink({
  to,
  icon: Icon,
  active,
  children,
  onNavigate,
}: {
  to: string;
  icon: LucideIcon;
  active: boolean;
  children: ReactNode;
  onNavigate?: () => void;
}) {
  return (
    <a
      href={to}
      aria-current={active ? "page" : undefined}
      onClick={onNavigate}
      className={cn(
        "flex h-12 items-center gap-3.5 rounded-xl px-4 text-[15px] font-semibold transition-colors duration-150",
        focusRing,
        active ? "bg-primary-100/80 text-navy-800" : "text-navy-950 hover:bg-white/70",
      )}
    >
      <Icon aria-hidden="true" className={cn("h-6 w-6 shrink-0", active ? "text-navy-800" : "text-navy-900")} strokeWidth={1.8} />
      <span className="truncate">{children}</span>
    </a>
  );
}

function Logo() {
  return (
    <a href={href({ name: "tutor" })} className={cn("flex items-center gap-2.5 rounded-md", focusRing)}>
      <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-navy-600 via-navy-800 to-navy-950 text-white shadow-[0_10px_24px_-10px_rgb(10_36_114/0.7)]">
        <Glasses aria-hidden="true" className="h-7 w-7" />
      </span>
      <span className="text-[20px] font-bold tracking-tight text-navy-950">StudyLens</span>
    </a>
  );
}

/** The soft books-and-cap illustration at the bottom of the sidebar. */
function SidebarArt() {
  return (
    <div aria-hidden="true" className="pointer-events-none relative hidden h-[230px] shrink-0 overflow-hidden lg:block">
      <div className="absolute -left-16 bottom-0 h-56 w-72 rounded-full bg-primary-200/40 blur-2xl" />
      <svg viewBox="0 0 240 200" className="absolute bottom-2 left-4 h-[200px] w-[240px]">
        <defs>
          <linearGradient id="bk1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#3C93C9" /><stop offset="1" stopColor="#0A2472" /></linearGradient>
          <linearGradient id="bk2" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#A6E1FA" /><stop offset="1" stopColor="#3C93C9" /></linearGradient>
          <linearGradient id="cap" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#3C93C9" /><stop offset="1" stopColor="#001C55" /></linearGradient>
        </defs>
        <ellipse cx="110" cy="188" rx="96" ry="9" fill="#0A2472" opacity="0.08" />
        <rect x="18" y="146" width="186" height="38" rx="9" fill="url(#bk1)" />
        <rect x="34" y="152" width="166" height="26" rx="5" fill="#fff" opacity="0.95" />
        <path d="M34 158h166M34 164h166M34 170h166" stroke="#DCF1FD" strokeWidth="2" />
        <rect x="30" y="110" width="170" height="36" rx="9" fill="url(#bk2)" />
        <rect x="46" y="116" width="150" height="24" rx="5" fill="#fff" opacity="0.95" />
        <path d="M46 122h150M46 128h150M46 134h150" stroke="#DCF1FD" strokeWidth="2" />
        <rect x="44" y="78" width="148" height="32" rx="8" fill="url(#bk1)" opacity="0.85" />
        <rect x="58" y="84" width="130" height="20" rx="4" fill="#fff" opacity="0.95" />
        <path d="M118 30 L186 52 L118 74 L50 52 Z" fill="url(#cap)" />
        <path d="M80 62 v14 c0 8 76 8 76 0 v-14 l-38 12 z" fill="#0A2472" />
        <path d="M186 52 v30" stroke="#0A2472" strokeWidth="3" />
        <circle cx="186" cy="86" r="5" fill="#0E6BA8" />
      </svg>
    </div>
  );
}

function SidebarContent({ route, onNavigate }: { route: Route; onNavigate?: () => void }) {
  const { modules, xpSummary } = useModules();
  const activeModuleId = route.name === "module" || route.name === "exam" ? route.moduleId : null;
  const quick = modules.slice(0, MAX_QUICK_MODULES);

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex h-24 shrink-0 items-center px-6">
        <Logo />
      </div>
      <nav aria-label="Primary" className="relative min-h-0 flex-1 overflow-y-auto px-4 pb-4 pt-2">
        <ul className="space-y-1.5">
          <li>
            <NavLink to={href({ name: "tutor" })} icon={MessageCircle} active={false} onNavigate={onNavigate}>
              Parler au tuteur
            </NavLink>
          </li>
          <li>
            <NavLink to={href({ name: "glasses" })} icon={Glasses} active={false} onNavigate={onNavigate}>
              Lunettes en direct
            </NavLink>
          </li>
          <li>
            <NavLink to={href({ name: "dashboard" })} icon={LayoutGrid} active={route.name === "dashboard"} onNavigate={onNavigate}>
              Espace académique
            </NavLink>
          </li>
          <li>
            <NavLink
              to={href({ name: "modules" })}
              icon={BookOpen}
              active={route.name === "modules" || route.name === "module"}
              onNavigate={onNavigate}
            >
              Modules
            </NavLink>
          </li>
        </ul>

        {quick.length > 0 ? (
          <div className="mt-6">
            <p className="px-4 text-[11px] font-bold uppercase tracking-[0.12em] text-ink-faint">Mes modules</p>
            <ul className="mt-2 space-y-0.5">
              {quick.map((module) => {
                const percent = Math.round(module.mastery_score * 100);
                const dot = masteryDot(percent);
                const active = module.id === activeModuleId;
                return (
                  <li key={module.id}>
                    <a
                      href={href({ name: "module", moduleId: module.id, tab: "overview" })}
                      aria-current={active ? "page" : undefined}
                      onClick={onNavigate}
                      className={cn(
                        "flex h-8 items-center gap-3 rounded-md px-3 text-[13px] transition-colors duration-150",
                        focusRing,
                        active ? "bg-subtle font-medium text-ink" : "text-ink-muted hover:bg-subtle hover:text-ink",
                      )}
                    >
                      <span aria-hidden="true" className={cn("h-2 w-2 shrink-0 rounded-full", dot.className)} />
                      <span className="truncate">{module.title}</span>
                      <span className="sr-only">
                        , {percent}% mastery ({dot.label})
                      </span>
                    </a>
                  </li>
                );
              })}
            </ul>
          </div>
        ) : null}
      </nav>
      <SidebarArt />
      <div className="relative shrink-0 border-t border-white/80 bg-white/40 px-5 py-4 backdrop-blur">
        <div className="flex items-center gap-3">
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-navy-800 to-navy-950 text-[15px] font-bold text-white">
            MS
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-[15px] font-bold text-navy-950">Mouad Soughou</p>
            <p className="truncate text-[13px] font-medium text-ink-muted">
              Étudiant ENIAD{xpSummary ? ` · Niv. ${xpSummary.level} · ${xpSummary.totalXp} XP` : ""}
            </p>
          </div>
          <ChevronDown aria-hidden="true" className="h-4 w-4 shrink-0 text-navy-900" />
        </div>
      </div>
    </div>
  );
}

function Drawer({ open, onClose, route }: { open: boolean; onClose: () => void; route: Route }) {
  const ref = useRef<HTMLDivElement>(null);
  useScrollLock(open);
  useFocusTrap(ref, { active: open, onEscape: onClose });

  if (!open) {
    return null;
  }
  return (
    <div className="fixed inset-0 z-40 lg:hidden">
      <div aria-hidden="true" className="absolute inset-0 bg-ink/30" onClick={onClose} />
      <div
        ref={ref}
        role="dialog"
        aria-modal="true"
        aria-label="Navigation"
        tabIndex={-1}
        className="absolute inset-y-0 left-0 w-[280px] max-w-[85vw] border-r border-line bg-surface shadow-lg focus:outline-none"
      >
        <IconButton aria-label="Close navigation" icon={X} onClick={onClose} className="absolute right-2 top-2.5" />
        <SidebarContent route={route} onNavigate={onClose} />
      </div>
    </div>
  );
}

export interface AppShellProps {
  route: Route;
  /** Focus layout: no sidebar or top navigation (exam room). */
  focus?: boolean;
  /** Exit control shown in focus mode. */
  focusExit?: { href: string; label: string; onClick?: (event: MouseEvent<HTMLAnchorElement>) => void };
  children: ReactNode;
}

export function AppShell({ route, focus = false, focusExit, children }: AppShellProps) {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const menuRef = useRef<HTMLButtonElement>(null);

  // Close the drawer on navigation and when the viewport grows into the sidebar layout.
  useEffect(() => {
    setDrawerOpen(false);
  }, [route]);
  useEffect(() => {
    const mq = window.matchMedia?.("(min-width: 1024px)");
    if (!mq) return;
    const onChange = () => mq.matches && setDrawerOpen(false);
    mq.addEventListener?.("change", onChange);
    return () => mq.removeEventListener?.("change", onChange);
  }, []);

  const skip = (
    <a
      href="#main"
      onClick={(event) => {
        event.preventDefault();
        document.getElementById("main")?.focus();
      }}
      className="sr-only rounded-md bg-surface px-3 py-2 text-sm font-medium text-ink shadow-lg focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50"
    >
      Skip to content
    </a>
  );

  if (focus) {
    return (
      <div className="min-h-screen bg-canvas">
        {skip}
        {focusExit ? (
          <div className="border-b border-line bg-surface">
            <div className="mx-auto flex h-12 max-w-6xl items-center px-4 sm:px-6 lg:px-8">
              <a
                href={focusExit.href}
                onClick={focusExit.onClick}
                className={cn(
                  "inline-flex items-center gap-2 rounded-md text-sm font-medium text-ink-muted hover:text-ink",
                  focusRing,
                )}
              >
                <ArrowLeft aria-hidden="true" className="h-4 w-4" />
                {focusExit.label}
              </a>
            </div>
          </div>
        ) : null}
        <main id="main" tabIndex={-1} className="focus:outline-none">
          {children}
        </main>
      </div>
    );
  }

  return (
    <div className="relative min-h-screen bg-gradient-to-br from-white via-[#F3F9FE] to-[#E6F3FC]">
      {skip}
      <div aria-hidden="true" className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -right-40 -top-40 h-[520px] w-[520px] rounded-full bg-primary-200/30 blur-3xl" />
        <div className="absolute right-1/4 top-1/3 h-[380px] w-[680px] -rotate-12 rounded-[50%] bg-white/50 blur-2xl" />
        <div className="absolute -bottom-48 left-1/3 h-[460px] w-[760px] rounded-full bg-primary-100/60 blur-3xl" />
      </div>
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[284px] border-r border-white/80 bg-gradient-to-b from-white/80 to-[#EEF7FD]/90 backdrop-blur-xl lg:block">
        <SidebarContent route={route} />
      </aside>

      <header className="sticky top-0 z-30 flex h-14 items-center gap-2 border-b border-line bg-surface px-3 lg:hidden">
        <IconButton
          ref={menuRef}
          aria-label="Open navigation"
          aria-expanded={drawerOpen}
          icon={Menu}
          onClick={() => setDrawerOpen(true)}
        />
        <Logo />
      </header>
      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)} route={route} />

      <div className="relative lg:pl-[284px]">
        <main id="main" tabIndex={-1} className="mx-auto max-w-[1320px] px-4 py-6 focus:outline-none sm:px-6 lg:px-10 lg:py-10">
          {children}
        </main>
      </div>
    </div>
  );
}
