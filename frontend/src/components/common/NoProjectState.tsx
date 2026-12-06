import { RefreshCw, PlusCircle } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useSeedBenchmarkMutation } from "../../hooks/useCapitalLensQueries";
import { Button } from "../ui/Button";
import { EmptyState } from "../ui/EmptyState";
import { ErrorBanner } from "../ui/ErrorBanner";

export function NoProjectState({
  title = "No investment project selected",
  description = "Restore the canonical hypothetical benchmark projects or create a new capital budgeting model to begin.",
}: {
  title?: string;
  description?: string;
}) {
  const navigate = useNavigate();
  const seedMutation = useSeedBenchmarkMutation();

  return (
    <div className="space-y-4">
      {seedMutation.error && <ErrorBanner error={seedMutation.error} />}
      <EmptyState
        title={title}
        description={description}
        action={
          <>
            <Button
              onClick={() => seedMutation.mutate()}
              loading={seedMutation.isPending}
            >
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
              Restore Benchmark Projects
            </Button>
            <Button variant="outline" onClick={() => navigate("/projects")}>
              <PlusCircle className="h-4 w-4" aria-hidden="true" />
              Go to Investment Projects
            </Button>
          </>
        }
      />
    </div>
  );
}
