import { ArrowLeft, CalendarDays, ClipboardCheck, FileText, LayoutGrid, ListChecks, Sparkles, TrendingUp } from "lucide-react";

import { useModules } from "../../components/modules";
import { Alert, Button, ButtonLink, ProgressRing, Skeleton, Tabs, tabPanelProps, type TabItem } from "../../components/ui";
import { countdownText, formatShortDate } from "../../lib/format";
import { href, navigate, useRoute, type ModuleTab } from "../../lib/router";
import { ModuleDataProvider, useModuleData } from "./ModuleContext";
import { nextUpcomingExam } from "./helpers";
import ExamsTab from "./tabs/ExamsTab";
import MaterialsTab from "./tabs/MaterialsTab";
import OverviewTab from "./tabs/OverviewTab";
import PlanningTab from "./tabs/PlanningTab";
import ProgressTab from "./tabs/ProgressTab";
import QcmTab from "./tabs/QcmTab";
import SummaryTab from "./tabs/SummaryTab";

const TAB_ITEMS: ReadonlyArray<TabItem<ModuleTab>> = [
  { id: "overview", label: "Overview", icon: LayoutGrid },
  { id: "materials", label: "Materials", icon: FileText },
  { id: "summary", label: "AI summary", icon: Sparkles },
  { id: "qcm", label: "QCM", icon: ListChecks },
  { id: "exams", label: "DS Blanc", icon: ClipboardCheck },
  { id: "planning", label: "Planning", icon: CalendarDays },
  { id: "progress", label: "Progress", icon: TrendingUp },
];

const PANELS: Record<ModuleTab, () => JSX.Element> = {
  overview: OverviewTab,
  materials: MaterialsTab,
  summary: SummaryTab,
  qcm: QcmTab,
  exams: ExamsTab,
  planning: PlanningTab,
  progress: ProgressTab,
};

function BackLink() {
  const { reload } = useModules();
  return (
    <ButtonLink href={href({ name: "modules" })} variant="ghost" size="sm" icon={ArrowLeft} onClick={reload} className="-ml-2.5">
      All modules
    </ButtonLink>
  );
}

function WorkspaceSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading module">
      <Skeleton className="h-8 w-28" />
      <div className="flex items-center gap-4">
        <Skeleton className="h-14 w-14 rounded-full" />
        <div className="space-y-2">
          <Skeleton className="h-7 w-64" />
          <Skeleton className="h-4 w-96 max-w-full" />
        </div>
      </div>
      <Skeleton className="h-10 w-full" />
      <Skeleton className="h-40 w-full" />
    </div>
  );
}

function WorkspaceBody({ tab }: { tab: ModuleTab }) {
  const { moduleId, module, documents, exams, xp, warning, setWarning } = useModuleData();
  const next = nextUpcomingExam(exams);
  const Panel = PANELS[tab];

  return (
    <div className="space-y-6">
      <div>
        <BackLink />
        <header className="mt-2 flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex min-w-0 items-start gap-4">
            <ProgressRing value={module.mastery_score * 100} size={56} strokeWidth={5} label="Mastery" />
            <div className="min-w-0">
              <h1 className="break-words text-2xl font-semibold leading-8 tracking-tight text-ink">{module.title}</h1>
              <p className="mt-1 max-w-2xl text-sm text-ink-muted">{module.description || "No description"}</p>
            </div>
          </div>
          <dl className="flex shrink-0 flex-wrap gap-x-6 gap-y-2 text-[13px]">
            <div>
              <dt className="text-xs font-medium text-ink-faint">Documents</dt>
              <dd className="font-medium tabular-nums text-ink">{documents.length}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-ink-faint">Next exam</dt>
              <dd className="font-medium text-ink">
                {next ? `${countdownText(next.exam_date)} · ${formatShortDate(next.exam_date)}` : "None scheduled"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-ink-faint">XP</dt>
              <dd className="font-medium tabular-nums text-ink">{xp ? `${xp.total_xp} · Level ${xp.level}` : "—"}</dd>
            </div>
          </dl>
        </header>
      </div>

      {warning ? (
        <Alert tone="warning" onDismiss={() => setWarning(null)}>
          {warning}
        </Alert>
      ) : null}

      <div>
        <Tabs
          tabs={TAB_ITEMS}
          value={tab}
          onChange={(id) => navigate({ name: "module", moduleId, tab: id })}
          idPrefix="module"
          aria-label="Module sections"
        />
        <div {...tabPanelProps("module", tab)} className="pt-6 focus:outline-none">
          <Panel />
        </div>
      </div>
    </div>
  );
}

export default function ModuleWorkspace({ moduleId, tab }: { moduleId: number; tab?: ModuleTab }) {
  const route = useRoute();
  const activeTab: ModuleTab = tab ?? (route.name === "module" ? route.tab : "overview");

  return (
    <ModuleDataProvider
      key={moduleId}
      moduleId={moduleId}
      renderLoading={() => <WorkspaceSkeleton />}
      renderError={(message, retry) => (
        <div className="max-w-2xl space-y-4">
          <BackLink />
          <Alert
            tone="danger"
            action={
              <Button size="sm" variant="secondary" onClick={retry}>
                Retry
              </Button>
            }
          >
            {message}
          </Alert>
        </div>
      )}
    >
      <WorkspaceBody tab={activeTab} />
    </ModuleDataProvider>
  );
}
