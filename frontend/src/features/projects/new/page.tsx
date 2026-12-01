import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Button } from "../../../components/ui/button";
import { Field } from "../../../components/ui/field";
import { Input } from "../../../components/ui/input";
import { Select } from "../../../components/ui/select";
import { api, ApiError } from "../../../lib/api";
import {
  IMPORT_AUTHORIZATION_NOTICE,
  IMPORT_NOTICE_VERSION,
  type ImportJobResponse,
  type ProjectResponse,
  type UploadResponse,
} from "../../../lib/generated";
import {
  CLIP_COUNT_MAX,
  CLIP_COUNT_MIN,
  DURATION_MAX_SECONDS,
  DURATION_MIN_SECONDS,
  defaultSettings,
  mapApiErrorToFields,
  validateForm,
  type FieldErrors,
  type FieldKey,
  type NewProjectForm,
  type SourceType,
} from "./validation";

function initialForm(): NewProjectForm {
  return {
    name: "",
    sourceType: "youtube",
    url: "",
    authorized: false,
    file: null,
    settings: defaultSettings(),
  };
}

type FormError = { message: string; code: string | null; hint: string | null };

type SubmitOutcome = {
  project: ProjectResponse;
  source: UploadResponse | ImportJobResponse;
};

const SOURCE_ONLY_FIELDS: FieldKey[] = ["url", "authorized", "file"];

export function NewProjectPage() {
  const [form, setForm] = useState<NewProjectForm>(initialForm);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<FormError | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [createdProject, setCreatedProject] = useState<ProjectResponse | null>(null);
  const [outcome, setOutcome] = useState<SubmitOutcome | null>(null);

  const notice = useQuery({
    queryKey: ["import-authorization"],
    queryFn: ({ signal }) => api.importAuthorization(signal),
    staleTime: 60 * 60 * 1000,
    retry: 1,
  });
  const noticeText = notice.data?.text ?? IMPORT_AUTHORIZATION_NOTICE;
  const noticeVersion = notice.data?.version ?? IMPORT_NOTICE_VERSION;

  function clearError(key: string) {
    setFieldErrors((previous) => {
      if (!(key in previous)) return previous;
      const next: FieldErrors = { ...previous };
      delete (next as Record<string, unknown>)[key];
      return next;
    });
  }

  function update<K extends keyof NewProjectForm>(key: K, value: NewProjectForm[K]) {
    setForm((previous) => ({ ...previous, [key]: value }));
    clearError(key);
  }

  function updateSetting<K extends keyof NewProjectForm["settings"]>(
    key: K,
    value: NewProjectForm["settings"][K],
  ) {
    setForm((previous) => ({
      ...previous,
      settings: { ...previous.settings, [key]: value },
    }));
    clearError(key);
  }

  function switchSourceType(sourceType: SourceType) {
    setForm((previous) => ({ ...previous, sourceType }));
    setFieldErrors((previous) => {
      const next: FieldErrors = { ...previous };
      for (const key of SOURCE_ONLY_FIELDS) delete next[key];
      return next;
    });
  }

  function reset() {
    setForm(initialForm());
    setFieldErrors({});
    setFormError(null);
    setCreatedProject(null);
    setOutcome(null);
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const errors = validateForm(form);
    setFieldErrors(errors);
    setFormError(null);
    if (Object.keys(errors).length > 0) return;
    setSubmitting(true);
    try {
      const project = createdProject ?? (await api.createProject(form.name.trim()));
      setCreatedProject(project);
      const source =
        form.sourceType === "youtube"
          ? await api.submitYoutubeImport(project.id, {
              url: form.url.trim(),
              authorized: true,
              notice_version: noticeVersion,
            })
          : await api.uploadSource(project.id, form.file!);
      setOutcome({ project, source });
    } catch (error) {
      if (error instanceof ApiError) {
        const mapped = mapApiErrorToFields(error);
        setFieldErrors((previous) => ({ ...previous, ...mapped }));
        if (Object.keys(mapped).length === 0) {
          setFormError({ message: error.message, code: error.code, hint: error.hint });
        }
      } else {
        setFormError({
          message: "Something went wrong. Try again.",
          code: null,
          hint: null,
        });
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (outcome) {
    const { project, source } = outcome;
    const summary =
      "job_id" in source
        ? {
            kind: "import" as const,
            headline:
              "The import job is queued. Download and processing stages arrive in later phases.",
            detail: `Import job queued (${source.job_id})`,
            status: source.status,
          }
        : {
            kind: "upload" as const,
            headline:
              "The source is uploaded. Inspection and processing stages arrive in later phases.",
            detail: `Uploaded ${source.original_ref}`,
            status: source.ingest_status,
          };
    return (
      <section className="max-w-3xl">
        <p className="eyebrow">PROJECT CREATED</p>
        <h1>Project created</h1>
        <p className="mt-4 text-muted">{summary.headline}</p>
        <div className="panel mt-8">
          <h2>Project</h2>
          <dl className="details">
            <dt>Name</dt>
            <dd>{project.name}</dd>
            <dt>ID</dt>
            <dd className="break-all">{project.id}</dd>
            <dt>Source</dt>
            <dd>{summary.detail}</dd>
            <dt>Status</dt>
            <dd>{summary.status}</dd>
          </dl>
        </div>
        <div className="panel mt-6">
          <h2>Clip settings</h2>
          <p className="mt-2 text-sm text-muted">
            Recorded for this session only. Saving project defaults arrives with the
            processing pipeline.
          </p>
          <dl className="details">
            <dt>Target duration</dt>
            <dd>{form.settings.targetDurationSeconds} s</dd>
            <dt>Clips</dt>
            <dd>{form.settings.clipCount}</dd>
            <dt>Language</dt>
            <dd>{form.settings.language}</dd>
            <dt>AI profile</dt>
            <dd>{form.settings.profile}</dd>
            <dt>Export profile</dt>
            <dd>{form.settings.exportProfile}</dd>
          </dl>
        </div>
        <div className="mt-8 flex flex-wrap gap-4">
          <Button onClick={reset}>Create another project</Button>
          <Button variant="outline" asChild>
            <Link to="/">Back to dashboard</Link>
          </Button>
        </div>
      </section>
    );
  }

  return (
    <section className="max-w-3xl">
      <p className="eyebrow">INGESTION</p>
      <h1>New project</h1>
      <p className="mt-4 text-muted">
        Import an authorized YouTube video or upload a local file, then confirm clip
        settings.
      </p>
      <form className="panel mt-8" noValidate onSubmit={(event) => void onSubmit(event)}>
        <h2>Project</h2>
        <div className="mt-4">
          <Field
            id="project-name"
            label="Project name"
            hint="Shown in your project list."
            error={fieldErrors.name}
          >
            <Input
              id="project-name"
              name="name"
              autoComplete="off"
              aria-invalid={fieldErrors.name ? true : undefined}
              value={form.name}
              onChange={(event) => update("name", event.target.value)}
            />
          </Field>
        </div>

        <fieldset className="mt-6 border-0 p-0">
          <legend className="text-sm font-semibold">Source</legend>
          <div className="mt-2 flex flex-wrap gap-6">
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="source-type"
                value="youtube"
                checked={form.sourceType === "youtube"}
                onChange={() => switchSourceType("youtube")}
              />
              YouTube URL
            </label>
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="source-type"
                value="upload"
                checked={form.sourceType === "upload"}
                onChange={() => switchSourceType("upload")}
              />
              Local upload
            </label>
          </div>
        </fieldset>

        {form.sourceType === "youtube" ? (
          <div className="mt-6">
            <aside className="panel" aria-label="Import permissions">
              <h2>Import permissions</h2>
              <p className="mt-2 text-muted">{noticeText}</p>
            </aside>
            <div className="mt-4">
              <Field id="source-url" label="Video URL" error={fieldErrors.url}>
                <Input
                  id="source-url"
                  name="url"
                  type="url"
                  placeholder="https://youtu.be/abc12345678"
                  aria-invalid={fieldErrors.url ? true : undefined}
                  value={form.url}
                  onChange={(event) => update("url", event.target.value)}
                />
              </Field>
            </div>
            <div className="mt-4">
              <label
                className="flex items-start gap-2 text-sm"
                htmlFor="source-authorized"
              >
                <input
                  id="source-authorized"
                  type="checkbox"
                  className="mt-0.5"
                  aria-invalid={fieldErrors.authorized ? true : undefined}
                  checked={form.authorized}
                  onChange={(event) => update("authorized", event.target.checked)}
                />
                <span>I own this video or have permission to import it.</span>
              </label>
              {fieldErrors.authorized ? (
                <p role="alert" className="mt-2 text-sm">
                  {fieldErrors.authorized}
                </p>
              ) : null}
            </div>
          </div>
        ) : (
          <div className="mt-6">
            <Field
              id="source-file"
              label="Video file"
              hint="MP4, MOV, AVI, MKV or WebM. Uploaded from this machine only."
              error={fieldErrors.file}
            >
              <Input
                id="source-file"
                name="file"
                type="file"
                accept=".mp4,.mov,.avi,.mkv,.webm"
                aria-invalid={fieldErrors.file ? true : undefined}
                onChange={(event) => update("file", event.target.files?.[0] ?? null)}
              />
            </Field>
          </div>
        )}

        <fieldset className="panel mt-6">
          <legend className="px-1 text-sm font-semibold">Clip settings</legend>
          <div className="mt-2 grid gap-4 sm:grid-cols-2">
            <Field
              id="setting-duration"
              label="Target duration (seconds)"
              hint={`${DURATION_MIN_SECONDS}-${DURATION_MAX_SECONDS} seconds.`}
              error={fieldErrors.targetDurationSeconds}
            >
              <Input
                id="setting-duration"
                name="duration"
                type="number"
                inputMode="numeric"
                min={DURATION_MIN_SECONDS}
                max={DURATION_MAX_SECONDS}
                step={1}
                aria-invalid={fieldErrors.targetDurationSeconds ? true : undefined}
                value={form.settings.targetDurationSeconds}
                onChange={(event) =>
                  updateSetting("targetDurationSeconds", event.target.value)
                }
              />
            </Field>
            <Field
              id="setting-clip-count"
              label="Number of clips"
              hint={`${CLIP_COUNT_MIN}-${CLIP_COUNT_MAX} clips.`}
              error={fieldErrors.clipCount}
            >
              <Input
                id="setting-clip-count"
                name="clipCount"
                type="number"
                inputMode="numeric"
                min={CLIP_COUNT_MIN}
                max={CLIP_COUNT_MAX}
                step={1}
                aria-invalid={fieldErrors.clipCount ? true : undefined}
                value={form.settings.clipCount}
                onChange={(event) => updateSetting("clipCount", event.target.value)}
              />
            </Field>
            <Field id="setting-language" label="Language">
              <Select
                id="setting-language"
                name="language"
                value={form.settings.language}
                onChange={(event) =>
                  updateSetting(
                    "language",
                    event.target.value as NewProjectForm["settings"]["language"],
                  )
                }
              >
                <option value="auto">Auto detect</option>
                <option value="en">English</option>
                <option value="fil">Filipino</option>
              </Select>
            </Field>
            <Field id="setting-profile" label="AI profile">
              <Select
                id="setting-profile"
                name="profile"
                value={form.settings.profile}
                onChange={(event) =>
                  updateSetting(
                    "profile",
                    event.target.value as NewProjectForm["settings"]["profile"],
                  )
                }
              >
                <option value="low-resource">Low resource (default)</option>
                <option value="balanced">Balanced</option>
                <option value="performance">Performance</option>
              </Select>
            </Field>
            <Field id="setting-export" label="Export profile">
              <Select
                id="setting-export"
                name="exportProfile"
                value={form.settings.exportProfile}
                onChange={(event) =>
                  updateSetting(
                    "exportProfile",
                    event.target.value as NewProjectForm["settings"]["exportProfile"],
                  )
                }
              >
                <option value="vertical_1080">Vertical 1080 x 1920</option>
                <option value="vertical_720">Vertical 720 x 1280</option>
              </Select>
            </Field>
          </div>
          <p className="mt-4 text-sm text-muted">
            Settings apply to the first processing run. Saving project defaults arrives
            with the processing pipeline.
          </p>
        </fieldset>

        {formError ? (
          <div className="panel mt-6" role="alert">
            <p className="font-semibold">{formError.code ?? "Request failed"}</p>
            <p className="mt-1">{formError.message}</p>
            {formError.hint ? <p className="mt-1 text-muted">{formError.hint}</p> : null}
          </div>
        ) : null}

        <div className="mt-6 flex flex-wrap items-center gap-4">
          <Button type="submit" disabled={submitting}>
            {submitting
              ? "Working..."
              : createdProject
                ? "Retry source submission"
                : "Create project"}
          </Button>
          <Button type="button" variant="outline" onClick={reset}>
            Clear
          </Button>
          {createdProject ? (
            <span className="text-sm text-muted">
              Project {createdProject.id} already exists; retry only resubmits the source.
            </span>
          ) : null}
        </div>
      </form>
    </section>
  );
}
