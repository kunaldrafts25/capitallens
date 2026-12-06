import { ShieldAlert } from "lucide-react";
import type { ProjectResponse } from "../../types/domain";
import { Badge } from "../ui/Badge";

export function HypotheticalNotice({
  project,
  compact = false,
}: {
  project?: ProjectResponse | null;
  compact?: boolean;
}) {
  const isHypothetical = project ? project.is_hypothetical : true;
  if (!isHypothetical) return null;

  const orgLabel =
    project?.organization_label || "Hypothetical Financial Services Organization";

  if (compact) {
    return (
      <Badge variant="teal">
        <ShieldAlert className="h-3 w-3" aria-hidden="true" />
        Hypothetical Case Study
      </Badge>
    );
  }

  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-teal-200/90 bg-teal-50/70 px-4 py-2.5 text-xs text-teal-950 dark:border-teal-900/70 dark:bg-teal-950/30 dark:text-teal-200">
      <div className="flex items-center gap-2">
        <ShieldAlert className="h-4 w-4 shrink-0 text-[#0F766E] dark:text-teal-400" aria-hidden="true" />
        <span>
          <strong className="font-semibold">Hypothetical Case Study:</strong>{" "}
          {orgLabel} — modeled for academic financial evaluation (MAHE MBO649 Track 2B) and not proprietary corporate data.
        </span>
      </div>
      {project?.is_benchmark && (
        <Badge variant="navy">Canonical Benchmark Anchor</Badge>
      )}
    </div>
  );
}
