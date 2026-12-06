import type { ApiErrorDetail, ApiErrorEnvelope } from "../types/domain";

const API_BASE = "/api/v1";

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly details: ApiErrorDetail[];

  constructor(
    message: string,
    status = 500,
    code = "REQUEST_FAILED",
    details: ApiErrorDetail[] = [],
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function parseErrorResponse(response: Response): Promise<ApiClientError> {
  const status = response.status;
  try {
    const payload = (await response.json()) as Partial<ApiErrorEnvelope> & {
      detail?: string | { msg?: string; loc?: (string | number)[] }[];
    };
    if (payload?.error) {
      return new ApiClientError(
        payload.error.message || `Request failed with status ${status}`,
        status,
        payload.error.code || "API_ERROR",
        payload.error.details || [],
      );
    }
    if (typeof payload?.detail === "string") {
      return new ApiClientError(payload.detail, status, "HTTP_ERROR");
    }
    if (Array.isArray(payload?.detail)) {
      const details: ApiErrorDetail[] = payload.detail.map((item) => ({
        field: item.loc?.join("."),
        reason: item.msg,
      }));
      return new ApiClientError(
        details.map((d) => `${d.field ?? "field"}: ${d.reason ?? "invalid"}`).join("; "),
        status,
        "VALIDATION_ERROR",
        details,
      );
    }
  } catch {
    // Non-JSON error body
  }
  return new ApiClientError(
    response.statusText || `HTTP error ${status}`,
    status,
    "HTTP_ERROR",
  );
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function apiUpload<T>(path: string, file: File): Promise<T> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  return (await response.json()) as T;
}

export async function apiDownload(
  path: string,
  fallbackFilename: string,
): Promise<{ blob: Blob; filename: string }> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) {
    throw await parseErrorResponse(response);
  }
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = disposition.match(/filename\*?=(?:UTF-8'')?["']?([^"';]+)["']?/i);
  const filename = match?.[1] ? decodeURIComponent(match[1]) : fallbackFilename;
  const blob = await response.blob();
  return { blob, filename };
}
