import { Check } from "lucide-react";

import { cn, focusRing } from "../../components/ui";
import type { DSBlancQuestion } from "../../types";
import { isAnswered, type Answers } from "./draft";

interface Props {
  questions: DSBlancQuestion[];
  answers: Answers;
  current: number;
  onSelect: (index: number) => void;
  disabled?: boolean;
}

/** Numbered exercise pills: a horizontal scroller on mobile, a wrapping grid on lg+. */
export function ExerciseNavigator({ questions, answers, current, onSelect, disabled = false }: Props) {
  return (
    <nav aria-label="Exercises">
      <p className="mb-2 hidden text-xs font-medium uppercase tracking-wide text-ink-faint lg:block">Exercises</p>
      <ol className="flex gap-2 overflow-x-auto py-1 lg:grid lg:grid-cols-4 lg:overflow-visible">
        {questions.map((question) => {
          const index = question.exercise_index;
          const answered = isAnswered(answers, index);
          const isCurrent = index === current;
          const state = `${answered ? "answered" : "blank"}${isCurrent ? ", current" : ""}`;
          return (
            <li key={index} className="shrink-0">
              <button
                type="button"
                disabled={disabled}
                onClick={() => onSelect(index)}
                aria-label={`Exercise ${index + 1}, ${state}`}
                aria-current={isCurrent ? "step" : undefined}
                className={cn(
                  "relative flex h-10 w-10 items-center justify-center rounded-md border text-sm font-semibold tabular-nums transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-50",
                  focusRing,
                  isCurrent
                    ? "border-primary-600 bg-primary-50 text-primary-700 ring-1 ring-primary-600"
                    : answered
                      ? "border-accent-500 bg-accent-100 text-accent-700 hover:bg-accent-200"
                      : "border-line-strong bg-surface text-ink-muted hover:bg-subtle",
                )}
              >
                {index + 1}
                {answered ? (
                  <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-accent-600 text-white">
                    <Check aria-hidden="true" className="h-3 w-3" />
                  </span>
                ) : null}
              </button>
            </li>
          );
        })}
      </ol>
      <p className="mt-2 hidden text-xs text-ink-faint lg:block">Check mark = answered. Blank answers score 0.</p>
    </nav>
  );
}
