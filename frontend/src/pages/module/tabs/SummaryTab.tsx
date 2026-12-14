import { useEffect, useRef } from "react";
import { Sparkles } from "lucide-react";

import RichText from "../../../components/RichText";
import { ModeBadge, ModeNote } from "../../../components/Ui";
import { Alert, Button, Card, CardHeader } from "../../../components/ui";
import { api } from "../../../lib/api";
import { sourcesLabel } from "../../../lib/attempts";
import { useModuleData } from "../ModuleContext";
import { DEMO_HELPER, GENERATING_HELPER, NEEDS_DOCUMENTS_HELPER } from "../copy";
import { useElapsedSeconds } from "../useElapsedSeconds";

export default function SummaryTab() {
  const { moduleId, documents, summary, quiz, dsGeneration } = useModuleData();
  const hasDocuments = documents.length > 0;
  const aiBusy = summary.busy || quiz.busy || dsGeneration.busy;
  const elapsed = useElapsedSeconds(summary.busy);
  const resultRef = useRef<HTMLDivElement>(null);
  const result = summary.result;

  useEffect(() => {
    if (result) {
      resultRef.current?.scrollIntoView?.({ behavior: "smooth", block: "start" });
    }
  }, [result]);

  function generate() {
    if (!hasDocuments) {
      return;
    }
    void summary.run((signal) => api.generateSummary(moduleId, signal), {
      fallback: "Failed to generate summary",
      cancelled:
        "The browser stopped waiting for summary generation. The server may continue processing until its deadline.",
    });
  }

  return (
    <div className="space-y-6">
      {summary.error ? (
        <Alert tone="danger" onDismiss={summary.clearMessages} dismissLabel="Dismiss error">
          {summary.error}
        </Alert>
      ) : null}
      {summary.notice ? (
        <Alert tone="info" onDismiss={summary.clearMessages}>
          {summary.notice}
        </Alert>
      ) : null}

      <Card>
        <CardHeader title="Source-grounded summary" description="Creates a summary from your uploaded course material." />
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button onClick={generate} disabled={!hasDocuments || aiBusy} loading={summary.busy} icon={Sparkles} aria-busy={summary.busy}>
            {summary.busy ? `Generating summary… ${elapsed}s` : result ? "Regenerate summary" : "Generate summary"}
          </Button>
          {summary.busy ? (
            <Button variant="secondary" onClick={summary.cancel}>
              Cancel
            </Button>
          ) : null}
        </div>
        <p className="mt-2 text-xs text-ink-faint">
          {!hasDocuments
            ? NEEDS_DOCUMENTS_HELPER
            : summary.busy
              ? GENERATING_HELPER
              : result?.mode === "demo"
                ? DEMO_HELPER
                : "Usually takes about 5–10 seconds."}
        </p>
      </Card>

      {result ? (
        <div ref={resultRef} aria-live="polite" className="scroll-mt-6">
          <Card className="max-w-3xl">
            <div className="flex flex-wrap items-center gap-2">
              <ModeBadge mode={result.mode} />
              <ModeNote mode={result.mode} />
            </div>
            <RichText className="mt-4 text-[15px] leading-7">{result.content}</RichText>
            {result.mode === "generated" && result.sources.length > 0 ? (
              <p className="mt-4 border-t border-line pt-3 text-xs text-ink-faint">Sources: {sourcesLabel(result.sources)}</p>
            ) : null}
          </Card>
        </div>
      ) : null}
    </div>
  );
}
