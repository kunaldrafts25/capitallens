import { forwardRef, useId, type InputHTMLAttributes, type TextareaHTMLAttributes } from "react";

interface BaseFieldProps {
  label: string;
  error?: string;
  hint?: string;
  suffix?: string;
  prefix?: string;
}

export const TextInput = forwardRef<
  HTMLInputElement,
  InputHTMLAttributes<HTMLInputElement> & BaseFieldProps
>(function TextInput({ label, error, hint, suffix, prefix, id, className = "", ...rest }, ref) {
  const autoId = useId();
  const inputId = id ?? autoId;
  const errorId = `${inputId}-error`;
  const hintId = `${inputId}-hint`;

  return (
    <div className="space-y-1">
      <label
        htmlFor={inputId}
        className="block text-xs font-medium text-slate-700 dark:text-slate-300"
      >
        {label}
      </label>
      <div className="relative flex items-center">
        {prefix && (
          <span className="pointer-events-none absolute left-3 text-xs font-medium text-slate-500 dark:text-slate-400">
            {prefix}
          </span>
        )}
        <input
          ref={ref}
          id={inputId}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? errorId : hint ? hintId : undefined}
          className={`h-9 w-full rounded-lg border bg-white text-sm text-slate-900 shadow-2xs transition-colors focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/20 focus:outline-none dark:bg-slate-900 dark:text-slate-100 ${
            error
              ? "border-rose-400 focus:border-rose-500 focus:ring-rose-500/20"
              : "border-slate-300 dark:border-slate-700"
          } ${prefix ? "pl-7" : "px-3"} ${suffix ? "pr-9" : "pr-3"} ${className}`}
          {...rest}
        />
        {suffix && (
          <span className="pointer-events-none absolute right-3 text-xs font-medium text-slate-500 dark:text-slate-400">
            {suffix}
          </span>
        )}
      </div>
      {error && (
        <p id={errorId} className="text-xs text-rose-600 dark:text-rose-400">
          {error}
        </p>
      )}
      {!error && hint && (
        <p id={hintId} className="text-xs text-slate-500 dark:text-slate-400">
          {hint}
        </p>
      )}
    </div>
  );
});

export const TextArea = forwardRef<
  HTMLTextAreaElement,
  TextareaHTMLAttributes<HTMLTextAreaElement> & Omit<BaseFieldProps, "prefix" | "suffix">
>(function TextArea({ label, error, hint, id, className = "", rows = 3, ...rest }, ref) {
  const autoId = useId();
  const inputId = id ?? autoId;
  const errorId = `${inputId}-error`;

  return (
    <div className="space-y-1">
      <label
        htmlFor={inputId}
        className="block text-xs font-medium text-slate-700 dark:text-slate-300"
      >
        {label}
      </label>
      <textarea
        ref={ref}
        id={inputId}
        rows={rows}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? errorId : undefined}
        className={`w-full rounded-lg border bg-white px-3 py-2 text-sm text-slate-900 shadow-2xs focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/20 focus:outline-none dark:bg-slate-900 dark:text-slate-100 ${
          error
            ? "border-rose-400"
            : "border-slate-300 dark:border-slate-700"
        } ${className}`}
        {...rest}
      />
      {error && (
        <p id={errorId} className="text-xs text-rose-600 dark:text-rose-400">
          {error}
        </p>
      )}
      {!error && hint && (
        <p className="text-xs text-slate-500 dark:text-slate-400">{hint}</p>
      )}
    </div>
  );
});

export const CheckboxField = forwardRef<
  HTMLInputElement,
  InputHTMLAttributes<HTMLInputElement> & { label: string; description?: string }
>(function CheckboxField({ label, description, id, ...rest }, ref) {
  const autoId = useId();
  const inputId = id ?? autoId;

  return (
    <div className="flex items-start gap-2.5">
      <input
        ref={ref}
        id={inputId}
        type="checkbox"
        className="mt-0.5 h-4 w-4 rounded border-slate-300 text-[#0F766E] focus:ring-[#0F766E] dark:border-slate-700 dark:bg-slate-900"
        {...rest}
      />
      <div>
        <label
          htmlFor={inputId}
          className="text-xs font-medium text-slate-800 dark:text-slate-200"
        >
          {label}
        </label>
        {description && (
          <p className="text-xs text-slate-500 dark:text-slate-400">{description}</p>
        )}
      </div>
    </div>
  );
});
