import { Info } from "lucide-react";

export function TooltipInfo({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <span className="group relative inline-flex items-center">
      <button
        type="button"
        aria-label={title}
        className="inline-flex h-4 w-4 items-center justify-center rounded-full text-slate-400 hover:text-slate-600 focus-visible:ring-2 focus-visible:ring-[#0F766E] focus-visible:outline-none dark:hover:text-slate-200"
      >
        <Info className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
      <span
        role="tooltip"
        className="pointer-events-none invisible absolute bottom-full left-1/2 z-40 mb-2 w-64 -translate-x-1/2 rounded-lg border border-slate-200 bg-white p-2.5 text-left text-xs text-slate-700 shadow-lg group-hover:visible group-focus-within:visible dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
      >
        <span className="block font-semibold text-slate-900 dark:text-white">{title}</span>
        <span className="mt-0.5 block leading-relaxed text-slate-600 dark:text-slate-300">
          {description}
        </span>
      </span>
    </span>
  );
}
