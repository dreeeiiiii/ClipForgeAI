import type { HealthResponse, Diagnostics, ResourceSnapshot } from "./generated";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); this.name = "ApiError"; }
}

async function request<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api/v1${path}`, { signal, headers: { "Accept": "application/json", "X-Requested-With": "clipforge" } });
  if (!response.ok) {
    let message = `Request failed (${response.status}). Try again.`;
    const body: unknown = await response.json().catch(() => null);
    if (body && typeof body === "object" && "error" in body && body.error && typeof body.error === "object" && "message" in body.error && typeof body.error.message === "string") message = body.error.message;
    throw new ApiError(response.status, message);
  }
  return await response.json() as T;
}

export const api = { health: (signal?: AbortSignal) => request<HealthResponse>("/health", signal), diagnostics: (signal?: AbortSignal) => request<Diagnostics>("/system/diagnostics", signal), resources: (signal?: AbortSignal) => request<ResourceSnapshot>("/system/resources", signal) };
