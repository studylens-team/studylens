import { useState, type FormEvent } from "react";

import { api } from "../../lib/api";
import type { Module } from "../../types";
import { Alert, Button, Dialog, Field, Input, Textarea } from "../ui";

export interface NewModuleDialogProps {
  open: boolean;
  onClose: () => void;
  onCreated: (module: Module) => void;
}

const EMPTY = { title: "", description: "", professor: "", topics: "", excluded: "" };

export function NewModuleDialog({ open, onClose, onCreated }: NewModuleDialogProps) {
  const [form, setForm] = useState(EMPTY);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const set = (key: keyof typeof EMPTY) => (value: string) => setForm((current) => ({ ...current, [key]: value }));

  function close() {
    if (submitting) {
      return;
    }
    setError(null);
    onClose();
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!form.title.trim() || submitting) {
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const created = await api.createModule({
        title: form.title.trim(),
        description: form.description.trim(),
        professor_instructions: form.professor.trim(),
        important_topics: form.topics.trim(),
        excluded_topics: form.excluded.trim(),
      });
      setForm(EMPTY);
      onCreated(created);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create module");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog
      open={open}
      onClose={close}
      title="New module"
      description="Create a course or subject to hold your documents, quizzes and exams."
      dismissible={!submitting}
      footer={
        <>
          <Button variant="secondary" onClick={close} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" form="new-module-form" loading={submitting} disabled={!form.title.trim()}>
            {submitting ? "Creating..." : "Create module"}
          </Button>
        </>
      }
    >
      <form id="new-module-form" onSubmit={handleSubmit} className="grid gap-4">
        {error ? <Alert tone="danger" onDismiss={() => setError(null)}>{error}</Alert> : null}
        <Field label="Title" required>
          <Input
            data-autofocus
            value={form.title}
            onChange={(event) => set("title")(event.target.value)}
            maxLength={200}
            placeholder="e.g. Data Structures"
          />
        </Field>
        <Field label="Description">
          <Input value={form.description} maxLength={5000} onChange={(event) => set("description")(event.target.value)} placeholder="Optional" />
        </Field>
        <Field label="Professor instructions">
          <Textarea
            value={form.professor}
            maxLength={5000}
            onChange={(event) => set("professor")(event.target.value)}
            placeholder="Exam focus, grading, etc."
          />
        </Field>
        <Field label="Important topics">
          <Textarea value={form.topics} maxLength={5000} onChange={(event) => set("topics")(event.target.value)} placeholder="Key topics" />
        </Field>
        <Field label="Excluded topics">
          <Textarea value={form.excluded} maxLength={5000} onChange={(event) => set("excluded")(event.target.value)} placeholder="Sections to skip" />
        </Field>
      </form>
    </Dialog>
  );
}
