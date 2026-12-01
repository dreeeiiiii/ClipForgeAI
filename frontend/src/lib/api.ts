import type {
  Diagnostics,
  ErrorBody,
  ErrorCode,
  HealthResponse,
  ImportAuthorizationNotice,
  ImportJobResponse,
  ProjectResponse,
  ResourceSnapshot,
  UploadResponse,
} from "./generated";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public code: ErrorCode | null = null,
    public hint: string | null = null,
    public retryable = false,
    public detail: Array<Record<string, unknown>> | null = null,
    public traceId: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type RequestOptions = {
  method?: string;
  body?: BodyInit | null;
  headers?: Record<string, string>;
  signal?: AbortSignal;
};

function errorBodyOf(payload: unknown): ErrorBody | null {
  if (typeof payload !== "object" || payload === null || !("error" in payload)) return null;
  const error = (payload as { error: unknown }).error;
  if (typeof error !== "object" || error === null) return null;
  const candidate = error as Partial<ErrorBody>;
  if (typeof candidate.message !== "string") return null;
  return candidate as ErrorBody;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, headers = {}, signal } = options;
  const response = await fetch(`/api/v1${path}`, {
    method,
    signal,
    body,
    headers: { Accept: "application/json", "X-Requested-With": "clipforge", ...headers },
  });
  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => null);
    const error = errorBodyOf(payload);
    throw new ApiError(
      response.status,
      error?.message ?? `Request failed (${response.status}). Try again.`,
      error?.code ?? null,
      error?.hint ?? null,
      error?.retryable ?? false,
      error?.detail ?? null,
      error?.trace_id ?? null,
    );
  }
  return (await response.json()) as T;
}

const UPLOAD_MEDIA_TYPES: Record<string, string> = {
  ".mp4": "video/mp4",
  ".mov": "video/quicktime",
  ".avi": "video/x-msvideo",
  ".mkv": "video/x-matroska",
  ".webm": "video/webm",
};

function uploadMediaType(filename: string): string | null {
  const dot = filename.lastIndexOf(".");
  if (dot <= 0) return null;
  return UPLOAD_MEDIA_TYPES[filename.slice(dot).toLowerCase()] ?? null;
}

export const api = {
  health: (signal?: AbortSignal) => request<HealthResponse>("/health", { signal }),
  diagnostics: (signal?: AbortSignal) => request<Diagnostics>("/system/diagnostics", { signal }),
  resources: (signal?: AbortSignal) => request<ResourceSnapshot>("/system/resources", { signal }),
  createProject: (name: string) =>
    request<ProjectResponse>("/projects", {
      method: "POST",
      body: JSON.stringify({ name }),
      headers: { "Content-Type": "application/json" },
    }),
  importAuthorization: (signal?: AbortSignal) =>
    request<ImportAuthorizationNotice>("/source-import/authorization", { signal }),
  submitYoutubeImport: (
    projectId: string,
    submission: { url: string; authorized: true; notice_version: string },
  ) =>
    request<ImportJobResponse>(`/projects/${projectId}/sources`, {
      method: "POST",
      body: JSON.stringify({ kind: "youtube", ...submission }),
      headers: { "Content-Type": "application/json" },
    }),
  uploadSource: (projectId: string, file: File): Promise<UploadResponse> => {
    const mediaType = uploadMediaType(file.name);
    if (!mediaType) {
      return Promise.reject(
        new ApiError(
          400,
          "Unsupported file type.",
          "UPLOAD_INVALID",
          "Choose an MP4, MOV, AVI, MKV or WebM file.",
        ),
      );
    }
    return request<UploadResponse>(
      `/projects/${projectId}/sources?filename=${encodeURIComponent(file.name)}`,
      { method: "POST", body: file, headers: { "Content-Type": mediaType } },
    );
  },
  jobStatus: (jobId: string) => request<ImportJobResponse>(`/jobs/${jobId}`),
  cancelJob: (jobId: string) =>
    request<ImportJobResponse>(`/jobs/${jobId}/cancel`, { method: "POST" }),
};
