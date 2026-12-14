import {
  createContext,
  forwardRef,
  useContext,
  useId,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";
import { ChevronDown } from "lucide-react";

import { cn, focusRing } from "./cn";

interface FieldContextValue {
  id: string;
  describedBy?: string;
  invalid: boolean;
  required: boolean;
}

const FieldContext = createContext<FieldContextValue | null>(null);

export interface FieldProps {
  label: string;
  hint?: ReactNode;
  error?: ReactNode;
  required?: boolean;
  className?: string;
  children: ReactNode;
}

/** Label above, hint/error below. The wrapped Input/Textarea/Select pick up id and aria wiring automatically. */
export function Field({ label, hint, error, required = false, className, children }: FieldProps) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  const describedBy = [errorId, hintId].filter(Boolean).join(" ") || undefined;
  return (
    <FieldContext.Provider value={{ id, describedBy, invalid: Boolean(error), required }}>
      <div className={cn("min-w-0", className)}>
        <label htmlFor={id} className="mb-1.5 block text-[13px] font-medium text-ink">
          {label}
          {required ? (
            <span aria-hidden="true" className="ml-0.5 text-ink-faint">
              *
            </span>
          ) : null}
        </label>
        {children}
        {hint && !error ? (
          <p id={hintId} className="mt-1.5 text-xs text-ink-faint">
            {hint}
          </p>
        ) : null}
        {error ? (
          <p id={errorId} className="mt-1.5 text-xs font-medium text-danger-700">
            {error}
          </p>
        ) : null}
      </div>
    </FieldContext.Provider>
  );
}

const controlBase = cn(
  "w-full rounded-md border bg-surface text-sm text-ink placeholder:text-ink-faint transition-colors duration-150",
  "disabled:cursor-not-allowed disabled:bg-subtle disabled:text-ink-faint",
  focusRing,
);

function controlProps(ctx: FieldContextValue | null, props: { id?: string; "aria-describedby"?: string }) {
  return {
    id: props.id ?? ctx?.id,
    "aria-describedby": props["aria-describedby"] ?? ctx?.describedBy,
    "aria-invalid": ctx?.invalid || undefined,
  };
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input(
  { className, ...props },
  ref,
) {
  const ctx = useContext(FieldContext);
  return (
    <input
      ref={ref}
      required={props.required ?? ctx?.required}
      {...props}
      {...controlProps(ctx, props)}
      className={cn(controlBase, "h-9 px-3", ctx?.invalid ? "border-danger-600" : "border-line-strong", className)}
    />
  );
});

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea(
  { className, rows = 3, ...props },
  ref,
) {
  const ctx = useContext(FieldContext);
  return (
    <textarea
      ref={ref}
      rows={rows}
      required={props.required ?? ctx?.required}
      {...props}
      {...controlProps(ctx, props)}
      className={cn(controlBase, "px-3 py-2 leading-5", ctx?.invalid ? "border-danger-600" : "border-line-strong", className)}
    />
  );
});

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(function Select(
  { className, children, ...props },
  ref,
) {
  const ctx = useContext(FieldContext);
  return (
    <div className="relative">
      <select
        ref={ref}
        required={props.required ?? ctx?.required}
        {...props}
        {...controlProps(ctx, props)}
        className={cn(
          controlBase,
          "h-9 appearance-none pl-3 pr-9",
          ctx?.invalid ? "border-danger-600" : "border-line-strong",
          className,
        )}
      >
        {children}
      </select>
      <ChevronDown
        aria-hidden="true"
        className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint"
      />
    </div>
  );
});
