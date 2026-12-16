import { forwardRef, useId } from "react";
import { cn } from "@/lib/utils";

const fieldBase =
  "w-full rounded-md border border-ink-200 bg-white px-3 text-sm text-ink-900 placeholder:text-ink-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/30 disabled:bg-ink-50 aria-[invalid=true]:border-red-500";

export function FieldShell({ label, error, hint, id, children }) {
  const generated = useId();
  const controlId = id ?? generated;
  const describedBy = [hint ? `${controlId}-hint` : null, error ? `${controlId}-error` : null].filter(Boolean).join(" ") || undefined;
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={controlId} className="text-sm font-medium text-ink-800">
        {label}
      </label>
      {children(controlId, describedBy)}
      {hint && !error ? (
        <p id={`${controlId}-hint`} className="text-xs text-ink-500">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={`${controlId}-error`} role="alert" className="text-xs text-red-600">
          {error}
        </p>
      ) : null}
    </div>
  );
}

export const TextField = forwardRef(function TextField({ label, error, hint, className, id, ...props }, ref) {
  return (
    <FieldShell label={label} error={error} hint={hint} id={id}>
      {(controlId, describedBy) => (
        <input
          ref={ref}
          id={controlId}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={describedBy}
          className={cn(fieldBase, "h-10", className)}
          {...props}
        />
      )}
    </FieldShell>
  );
});

export const TextAreaField = forwardRef(function TextAreaField({ label, error, hint, className, id, ...props }, ref) {
  return (
    <FieldShell label={label} error={error} hint={hint} id={id}>
      {(controlId, describedBy) => (
        <textarea
          ref={ref}
          id={controlId}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={describedBy}
          className={cn(fieldBase, "min-h-[96px] py-2 leading-relaxed", className)}
          {...props}
        />
      )}
    </FieldShell>
  );
});

export const SelectField = forwardRef(function SelectField({ label, error, hint, options, className, id, ...props }, ref) {
  return (
    <FieldShell label={label} error={error} hint={hint} id={id}>
      {(controlId, describedBy) => (
        <select
          ref={ref}
          id={controlId}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={describedBy}
          className={cn(fieldBase, "h-10", className)}
          {...props}
        >
          {options.map((o) => (
            <option key={o.value} value={o.value} disabled={o.disabled}>
              {o.label}
            </option>
          ))}
        </select>
      )}
    </FieldShell>
  );
});
