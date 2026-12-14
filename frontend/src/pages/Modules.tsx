import { useMemo, useState } from "react";
import { BookOpen, Plus, Search } from "lucide-react";

import { PageHeader } from "../components/layout";
import {
  ModuleCard,
  ModuleCardSkeleton,
  NewModuleDialog,
  localIsoDate,
  nextExamByModule,
  useModuleStats,
  useModules,
  useRefreshOnMount,
} from "../components/modules";
import { Alert, Button, EmptyState, Input } from "../components/ui";

export default function Modules() {
  const { modules, loading, error, reload, addModule } = useModules();
  useRefreshOnMount();
  const { statsByModule, loading: statsLoading, error: statsError, dismissError } = useModuleStats(modules);
  const [query, setQuery] = useState("");
  const [dialogOpen, setDialogOpen] = useState(false);

  const nextExam = useMemo(() => nextExamByModule(statsByModule, localIsoDate()), [statsByModule]);
  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return needle ? modules.filter((module) => module.title.toLowerCase().includes(needle)) : modules;
  }, [modules, query]);

  const newModuleButton = (
    <Button icon={Plus} onClick={() => setDialogOpen(true)}>
      New module
    </Button>
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Modules"
        description="Each module holds the documents, quizzes and exams for one course."
        actions={newModuleButton}
      />

      {statsError ? (
        <Alert tone="warning" onDismiss={dismissError}>
          {statsError}
        </Alert>
      ) : null}

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((key) => (
            <ModuleCardSkeleton key={key} />
          ))}
        </div>
      ) : error && modules.length === 0 ? (
        <Alert
          tone="danger"
          action={
            <Button size="sm" variant="secondary" onClick={reload}>
              Retry
            </Button>
          }
        >
          {error}
        </Alert>
      ) : modules.length === 0 ? (
        <EmptyState
          icon={BookOpen}
          title="No modules yet"
          description="Create your first module, then upload course documents to generate summaries, quizzes and mock exams."
          action={newModuleButton}
        />
      ) : (
        <>
          <div className="relative max-w-sm">
            <Search aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" />
            <Input
              type="search"
              aria-label="Search modules by title"
              placeholder="Search modules"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              className="pl-9"
            />
          </div>
          {filtered.length === 0 ? (
            <EmptyState
              icon={Search}
              title="No matching modules"
              description={`No module title contains "${query.trim()}".`}
              action={
                <Button variant="secondary" size="sm" onClick={() => setQuery("")}>
                  Clear search
                </Button>
              }
            />
          ) : (
            <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {filtered.map((module) => (
                <li key={module.id} className="min-w-0">
                  <ModuleCard
                    module={module}
                    stats={statsByModule[module.id]}
                    statsLoading={statsLoading}
                    nextExam={nextExam.get(module.id)}
                  />
                </li>
              ))}
            </ul>
          )}
        </>
      )}

      <NewModuleDialog open={dialogOpen} onClose={() => setDialogOpen(false)} onCreated={addModule} />
    </div>
  );
}
