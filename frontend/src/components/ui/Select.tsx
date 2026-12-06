import { forwardRef, useId, type SelectHTMLAttributes } from "react";

export interface SelectOption {
  value: string;
  label: string;
}

export const SelectField = forwardRef<
  HTMLSelectElement,
  SelectHTMLAttributes<HTMLSelectElement> & {
    label: string;
    options: SelectOption[];
    error?: string;
    hint?: string;
  }
>(function SelectField(
  { label, options, error, hint, id, className = "", ...rest },
  ref,
) {
  const autoId = useId();
  const selectId = id ?? autoId;

  return (
    <div className="space-y-1">
      <label
        htmlFor={selectId}
        className="block text-xs font-medium text-slate-700 dark:text-slate-300"
      >
        {label}
      </label>
      <select
        ref={ref}
        id={selectId}
        aria-invalid={Boolean(error)}
        className={`h-9 w-full rounded-lg border bg-white px-3 text-sm text-slate-900 shadow-2xs focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/20 focus:outline-none dark:bg-slate-900 dark:text-slate-100 ${
          error
            ? "border-rose-400"
            : "border-slate-300 dark:border-slate-700"
        } ${className}`}
        {...rest}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
      {error && (
        <p className="text-xs text-rose-600 dark:text-rose-400">{error}</p>
      )}
      {!error && hint && (
        <p className="text-xs text-slate-500 dark:text-slate-400">{hint}</p>
      )}
    </div>
  );
});
