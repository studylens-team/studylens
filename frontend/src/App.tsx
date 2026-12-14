import { useCallback, useEffect, useRef } from "react";

import { AppShell } from "./components/layout";
import { ModulesProvider } from "./components/modules";
import { href, useRoute } from "./lib/router";
import Dashboard from "./pages/Dashboard";
import ExamRoom from "./pages/exam/ExamRoom";
import ModuleWorkspace from "./pages/module/ModuleWorkspace";
import Modules from "./pages/Modules";
import Tutor from "./pages/Tutor";
import GlassesLive from "./pages/Glasses";

function Routes() {
  const route = useRoute();
  // The exam room registers a guard so leaving mid-exam asks for confirmation first.
  const exitGuardRef = useRef<(() => boolean) | null>(null);
  const registerExitGuard = useCallback((guard: (() => boolean) | null) => {
    exitGuardRef.current = guard;
  }, []);

  useEffect(() => {
    window.scrollTo?.(0, 0);
  }, [route]);

  if (route.name === "tutor") {
    // The platform's home: everything happens by talking, full screen.
    return <Tutor />;
  }
  if (route.name === "glasses") {
    // The glasses session, live: full screen, nothing to type.
    return <GlassesLive />;
  }

  const content = (() => {
    switch (route.name) {
      case "dashboard":
        return <Dashboard />;
      case "modules":
        return <Modules />;
      case "module":
        return <ModuleWorkspace key={route.moduleId} moduleId={route.moduleId} tab={route.tab} />;
      case "exam":
        return (
          <ExamRoom
            key={`${route.moduleId}-${route.examId}`}
            moduleId={route.moduleId}
            examId={route.examId}
            registerExitGuard={registerExitGuard}
          />
        );
    }
  })();

  return (
    <AppShell
      route={route}
      focus={route.name === "exam"}
      focusExit={
        route.name === "exam"
          ? {
              href: href({ name: "module", moduleId: route.moduleId, tab: "exams" }),
              label: "Exit to module",
              onClick: (event) => {
                if (exitGuardRef.current?.()) {
                  event.preventDefault();
                }
              },
            }
          : undefined
      }
    >
      {content}
    </AppShell>
  );
}

export default function App() {
  return (
    <ModulesProvider>
      <Routes />
    </ModulesProvider>
  );
}
