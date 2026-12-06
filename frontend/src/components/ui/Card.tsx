import type { ReactNode } from "react";

export function Card({
  className = "",
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <section
      className={`rounded-xl border border-slate-200 bg-white shadow-xs dark:border-slate-800 dark:bg-[#0F172A] ${className}`}
    >
      {children}
    </section>
  );
}

export function CardHeader({
  className = "",
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={`flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 px-5 py-4 dark:border-slate-800/80 ${className}`}
    >
      {children}
    </div>
  );
}

export function CardTitle({
  className = "",
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <h2
      className={`text-sm font-semibold tracking-tight text-slate-900 dark:text-slate-100 ${className}`}
    >
      {children}
    </h2>
  );
}

export function CardDescription({
  className = "",
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <p className={`mt-0.5 text-xs text-slate-500 dark:text-slate-400 ${className}`}>
      {children}
    </p>
  );
}

export function CardContent({
  className = "",
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return <div className={`px-5 py-4 ${className}`}>{children}</div>;
}

export type KpiTone = "default" | "positive" | "negative" | "warning" | "teal";

const TONE_VALUE_CLASS: Record<KpiTone, string> = {
  default: "text-slate-900 dark:text-slate-100",
  positive: "text-emerald-700 dark:text-emerald-400",
  negative: "text-rose-700 dark:text-rose-400",
  warning: "text-amber-700 dark:text-amber-400",
  teal: "text-[#0F766E] dark:text-teal-400",
};

export function KpiTile({
  label,
  value,
  subtext,
  tone = "default",
  badge,
}: {
  label: string;
  value: string;
  subtext?: string;
  tone?: KpiTone;
  badge?: ReactNode;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white px-4 py-3.5 shadow-xs dark:border-slate-800 dark:bg-[#0F172A]">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
          {label}
        </span>
        {badge}
      </div>
      <div
        className={`mt-1.5 text-xl font-bold tracking-tight tabular-nums ${TONE_VALUE_CLASS[tone]}`}
      >
        {value}
      </div>
      {subtext && (
        <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">{subtext}</div>
      )}
    </div>
  );
}
