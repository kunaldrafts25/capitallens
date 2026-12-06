import type { ReactNode } from "react";
import type { DecisionVerdict, IrrStatus } from "../../types/domain";

export type BadgeVariant =
  | "neutral"
  | "navy"
  | "teal"
  | "success"
  | "warning"
  | "danger"
  | "info";

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  neutral:
    "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300",
  navy: "border-slate-300 bg-[#0B132B] text-white dark:border-slate-600 dark:bg-slate-800 dark:text-slate-100",
  teal: "border-teal-200 bg-teal-50 text-teal-800 dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-300",
  success:
    "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300",
  warning:
    "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-300",
  danger:
    "border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-800 dark:bg-rose-950/60 dark:text-rose-300",
  info: "border-sky-200 bg-sky-50 text-sky-800 dark:border-sky-800 dark:bg-sky-950/60 dark:text-sky-300",
};

export function Badge({
  variant = "neutral",
  className = "",
  children,
}: {
  variant?: BadgeVariant;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium tracking-tight ${VARIANT_CLASSES[variant]} ${className}`}
    >
      {children}
    </span>
  );
}

export function VerdictBadge({
  verdict,
  label,
}: {
  verdict: DecisionVerdict;
  label?: string;
}) {
  const variantMap: Record<DecisionVerdict, BadgeVariant> = {
    APPROVE: "success",
    CONDITIONAL_APPROVE: "warning",
    FINANCIAL_BREAKEVEN: "info",
    REJECT: "danger",
    DEFER_FOR_REVIEW: "neutral",
  };
  return <Badge variant={variantMap[verdict]}>{label ?? verdict}</Badge>;
}

export function IrrStatusBadge({ status }: { status: IrrStatus }) {
  const map: Record<IrrStatus, { variant: BadgeVariant; label: string }> = {
    single_root: { variant: "success", label: "Unique IRR" },
    multiple_roots: { variant: "warning", label: "Multiple IRRs" },
    no_real_root: { variant: "danger", label: "No Real IRR" },
    all_zero: { variant: "neutral", label: "All-Zero CFs" },
    negative_irr: { variant: "warning", label: "Negative IRR" },
  };
  const cfg = map[status];
  return <Badge variant={cfg.variant}>{cfg.label}</Badge>;
}
