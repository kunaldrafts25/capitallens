import { AlertTriangle } from "lucide-react";
import { ApiClientError } from "../../services/apiClient";
import { Button } from "./Button";

export function ErrorBanner({
  error,
  title = "Unable to load financial data",
  onRetry,
}: {
  error: unknown;
  title?: string;
  onRetry?: () => void;
}) {
  if (!error) return null;

  let message = "An unexpected error occurred.";
  let details: { field?: string; reason?: string }[] = [];

  if (error instanceof ApiClientError) {
    message = error.message;
    details = error.details;
  } else if (error instanceof Error) {
    message = error.message;
  } else if (typeof error === "string") {
    message = error;
  }

  return (
    <div
      role="alert"
      className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3.5 text-rose-900 dark:border-rose-900/70 dark:bg-rose-950/40 dark:text-rose-200"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <AlertTriangle
            className="mt-0.5 h-4 w-4 shrink-0 text-rose-600 dark:text-rose-400"
            aria-hidden="true"
          />
          <div>
            <p className="text-sm font-semibold">{title}</p>
            <p className="mt-0.5 text-xs text-rose-800 dark:text-rose-300">{message}</p>
            {details.length > 0 && (
              <ul className="mt-1.5 list-disc pl-4 text-xs text-rose-700 dark:text-rose-300">
                {details.map((d, idx) => (
                  <li key={`${d.field ?? "detail"}-${idx}`}>
                    {d.field ? <span className="font-medium">{d.field}: </span> : null}
                    {d.reason}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
        {onRetry && (
          <Button variant="outline" size="sm" onClick={onRetry}>
            Retry
          </Button>
        )}
      </div>
    </div>
  );
}
