import type { ApiError } from "../../../lib/api";

export type SourceType = "youtube" | "upload";

export const UPLOAD_EXTENSIONS = [".mp4", ".mov", ".avi", ".mkv", ".webm"] as const;

export const DURATION_MIN_SECONDS = 30;
export const DURATION_MAX_SECONDS = 90;
export const DURATION_DEFAULT_SECONDS = 60;
export const CLIP_COUNT_MIN = 1;
export const CLIP_COUNT_MAX = 10;
export const CLIP_COUNT_DEFAULT = 4;

export type LanguageOption = "auto" | "en" | "fil";
export type ProfileOption = "low-resource" | "balanced" | "performance";
export type ExportProfileOption = "vertical_1080" | "vertical_720";

export interface NewProjectSettings {
  targetDurationSeconds: string;
  clipCount: string;
  language: LanguageOption;
  profile: ProfileOption;
  exportProfile: ExportProfileOption;
}

export interface NewProjectForm {
  name: string;
  sourceType: SourceType;
  url: string;
  authorized: boolean;
  file: File | null;
  settings: NewProjectSettings;
}

export type FieldKey =
  | "name"
  | "url"
  | "authorized"
  | "file"
  | "targetDurationSeconds"
  | "clipCount";

export type FieldErrors = Partial<Record<FieldKey, string>>;

export function defaultSettings(): NewProjectSettings {
  return {
    targetDurationSeconds: String(DURATION_DEFAULT_SECONDS),
    clipCount: String(CLIP_COUNT_DEFAULT),
    language: "auto",
    profile: "low-resource",
    exportProfile: "vertical_1080",
  };
}

function hasControlCharacters(value: string): boolean {
  for (const character of value) {
    const code = character.codePointAt(0) ?? 0;
    if (code < 32 || code === 127) return true;
  }
  return false;
}

export function validateName(name: string): string | null {
  const trimmed = name.trim();
  if (!trimmed) return "Project name is required.";
  if (trimmed.length > 200) return "Project name must be 200 characters or fewer.";
  if (hasControlCharacters(trimmed)) {
    return "Project name cannot contain control characters.";
  }
  return null;
}

const YOUTUBE_HOSTS = new Set([
  "youtube.com",
  "www.youtube.com",
  "m.youtube.com",
  "music.youtube.com",
  "youtu.be",
  "www.youtu.be",
]);

export function validateUrl(url: string): string | null {
  const trimmed = url.trim();
  if (!trimmed) return "Enter a video URL.";
  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    return "Enter a valid URL, for example https://youtu.be/abc12345678.";
  }
  if (parsed.protocol !== "https:") return "URL must use https://.";
  if (!YOUTUBE_HOSTS.has(parsed.hostname.toLowerCase())) {
    return "Only YouTube video links are supported.";
  }
  return null;
}

export function validateFile(file: File | null): string | null {
  if (!file) return "Choose a video file to upload.";
  const dot = file.name.lastIndexOf(".");
  const extension = dot > 0 ? file.name.slice(dot).toLowerCase() : "";
  if (!(UPLOAD_EXTENSIONS as readonly string[]).includes(extension)) {
    return "Choose an MP4, MOV, AVI, MKV or WebM file.";
  }
  if (file.size === 0) return "The selected file is empty.";
  return null;
}

export function validateDuration(raw: string): string | null {
  if (!raw.trim()) return "Target duration is required.";
  const value = Number(raw);
  if (!Number.isInteger(value)) {
    return `Enter a whole number of seconds between ${DURATION_MIN_SECONDS} and ${DURATION_MAX_SECONDS}.`;
  }
  if (value < DURATION_MIN_SECONDS || value > DURATION_MAX_SECONDS) {
    return `Duration must be between ${DURATION_MIN_SECONDS} and ${DURATION_MAX_SECONDS} seconds.`;
  }
  return null;
}

export function validateClipCount(raw: string): string | null {
  if (!raw.trim()) return "Number of clips is required.";
  const value = Number(raw);
  if (!Number.isInteger(value)) {
    return `Enter a whole number of clips between ${CLIP_COUNT_MIN} and ${CLIP_COUNT_MAX}.`;
  }
  if (value < CLIP_COUNT_MIN || value > CLIP_COUNT_MAX) {
    return `Clip count must be between ${CLIP_COUNT_MIN} and ${CLIP_COUNT_MAX}.`;
  }
  return null;
}

export function validateForm(form: NewProjectForm): FieldErrors {
  const errors: FieldErrors = {};
  const name = validateName(form.name);
  if (name) errors.name = name;
  const duration = validateDuration(form.settings.targetDurationSeconds);
  if (duration) errors.targetDurationSeconds = duration;
  const clipCount = validateClipCount(form.settings.clipCount);
  if (clipCount) errors.clipCount = clipCount;
  if (form.sourceType === "youtube") {
    const url = validateUrl(form.url);
    if (url) errors.url = url;
    if (!form.authorized) {
      errors.authorized = "Confirm you are authorized to use this video.";
    }
  } else {
    const file = validateFile(form.file);
    if (file) errors.file = file;
  }
  return errors;
}

const FIELD_BY_DETAIL_KEY: Record<string, FieldKey> = {
  name: "name",
  url: "url",
  authorized: "authorized",
  notice_version: "authorized",
  filename: "file",
};

const FIELD_BY_ERROR_CODE: Partial<Record<string, FieldKey>> = {
  INVALID_URL: "url",
  SSRF_BLOCKED: "url",
  URL_FETCH_FAILED: "url",
  URL_REDIRECT_LIMIT: "url",
  URL_TOO_LARGE: "url",
  UPLOAD_INVALID: "file",
  UPLOAD_TOO_LARGE: "file",
  SOURCE_FORMAT_UNSUPPORTED: "file",
};

export function mapApiErrorToFields(error: ApiError): FieldErrors {
  const fields: FieldErrors = {};
  for (const entry of error.detail ?? []) {
    const location = entry.location;
    if (!Array.isArray(location) || location.length === 0) continue;
    const field = FIELD_BY_DETAIL_KEY[String(location[location.length - 1])];
    if (!field || fields[field]) continue;
    fields[field] = typeof entry.message === "string" ? entry.message : error.message;
  }
  if (error.code) {
    const field = FIELD_BY_ERROR_CODE[error.code];
    if (field && !fields[field]) fields[field] = error.message;
  }
  return fields;
}
