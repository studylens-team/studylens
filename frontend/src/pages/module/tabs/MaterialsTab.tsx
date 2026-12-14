import { useRef, useState } from "react";
import { FileText, Upload } from "lucide-react";

import { Alert, Badge, Button, Card, CardHeader, EmptyState } from "../../../components/ui";
import { api } from "../../../lib/api";
import type { Document } from "../../../types";
import { useModuleData } from "../ModuleContext";
import { formatFileSize } from "../helpers";

export default function MaterialsTab() {
  const { moduleId, documents, setDocuments } = useModuleData();
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const uploadInputRef = useRef<HTMLInputElement>(null);

  async function handleUploadClick() {
    if (!file) {
      return;
    }

    setUploading(true);
    setError(null);
    setNotice(null);
    try {
      const createdDocument = (await api.uploadDocument(moduleId, file)) as Document;
      setDocuments((current) =>
        current.some((document) => document.id === createdDocument.id) ? current : [...current, createdDocument],
      );
      setFile(null);
      if (uploadInputRef.current) {
        uploadInputRef.current.value = "";
      }
      setNotice(`Uploaded and processed "${createdDocument.filename}".`);

      try {
        const refreshedDocuments = await api.listModuleDocuments(moduleId);
        setDocuments(refreshedDocuments);
      } catch (refreshError) {
        setError(
          `"${createdDocument.filename}" was uploaded successfully, but the document list could not be refreshed. ${
            refreshError instanceof Error ? refreshError.message : ""
          }`.trim(),
        );
      }
    } catch (uploadError) {
      setError(uploadError instanceof Error ? uploadError.message : "Failed to upload document");
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="space-y-6">
      {error ? (
        <Alert tone="danger" onDismiss={() => setError(null)} dismissLabel="Dismiss error">
          {error}
        </Alert>
      ) : null}
      {notice ? (
        <Alert tone="success" onDismiss={() => setNotice(null)}>
          {notice}
        </Alert>
      ) : null}

      <Card>
        <CardHeader
          title="Upload course PDF"
          description="PDFs are parsed locally. Each non-empty page becomes a source chunk."
        />
        <label htmlFor="course-pdf" className="mb-1.5 mt-4 block text-[13px] font-medium text-ink">
          Course PDF file
        </label>
        <input
          id="course-pdf"
          ref={uploadInputRef}
          type="file"
          accept="application/pdf,.pdf"
          onChange={(event) => {
            setFile(event.target.files?.[0] ?? null);
            setNotice(null);
            setError(null);
          }}
          className="block w-full rounded-md border border-line-strong bg-surface text-sm text-ink-muted file:mr-3 file:h-9 file:cursor-pointer file:border-0 file:border-r file:border-line-strong file:bg-subtle file:px-3.5 file:text-sm file:font-medium file:text-ink hover:file:bg-line focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
        />
        <div className="mt-4">
          <Button onClick={handleUploadClick} disabled={!file} loading={uploading} icon={Upload}>
            {uploading ? "Processing PDF..." : "Upload PDF"}
          </Button>
        </div>
      </Card>

      <Card padding="none">
        <div className="p-5 pb-3">
          <CardHeader title="Uploaded documents" description={documents.length > 0 ? `${documents.length} in this module` : undefined} />
        </div>
        {documents.length === 0 ? (
          <EmptyState compact icon={FileText} title="No documents uploaded yet" description="Upload a course PDF to unlock summaries, QCMs and DS Blancs." />
        ) : (
          <ul className="divide-y divide-line border-t border-line">
            {documents.map((document) => (
              <li key={document.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 text-sm">
                <span className="flex min-w-0 items-center gap-2.5">
                  <FileText aria-hidden="true" className="h-4 w-4 shrink-0 text-ink-faint" />
                  <span className="truncate font-medium text-ink">{document.filename}</span>
                  <span className="shrink-0 text-xs text-ink-faint">{formatFileSize(document.file_size)}</span>
                </span>
                <Badge tone="success" dot>
                  {document.status}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
