import { describe, expect, it } from "vitest";
import { ApiError } from "../../../lib/api";
import {
  CLIP_COUNT_MAX,
  CLIP_COUNT_MIN,
  DURATION_MAX_SECONDS,
  DURATION_MIN_SECONDS,
  defaultSettings,
  mapApiErrorToFields,
  validateClipCount,
  validateDuration,
  validateFile,
  validateForm,
  validateName,
  validateUrl,
  type NewProjectForm,
} from "./validation";

function baseForm(overrides: Partial<NewProjectForm> = {}): NewProjectForm {
  return {
    name: "Demo project",
    sourceType: "youtube",
    url: "https://youtu.be/dQw4w9WgXcQ",
    authorized: true,
    file: null,
    settings: defaultSettings(),
    ...overrides,
  };
}

describe("validateName", () => {
  it("requires a name", () => {
    expect(validateName("")).toBe("Project name is required.");
    expect(validateName("   ")).toBe("Project name is required.");
  });
  it("accepts a trimmed name", () => {
    expect(validateName("  Demo  ")).toBeNull();
  });
  it("rejects names over 200 characters", () => {
    expect(validateName("a".repeat(201))).toBe(
      "Project name must be 200 characters or fewer.",
    );
    expect(validateName("a".repeat(200))).toBeNull();
  });
  it("rejects control characters", () => {
    expect(validateName("bad\u0000name")).toBe(
      "Project name cannot contain control characters.",
    );
    expect(validateName("bad\u007fname")).toBe(
      "Project name cannot contain control characters.",
    );
    expect(validateName("tab\tname")).toBe(
      "Project name cannot contain control characters.",
    );
  });
});

describe("validateUrl", () => {
  it("requires a URL", () => {
    expect(validateUrl("")).toBe("Enter a video URL.");
    expect(validateUrl("  ")).toBe("Enter a video URL.");
  });
  it("rejects unparseable URLs", () => {
    expect(validateUrl("not a url")).toContain("Enter a valid URL");
  });
  it("requires https", () => {
    expect(validateUrl("http://youtu.be/dQw4w9WgXcQ")).toBe("URL must use https://.");
  });
  it("accepts YouTube hosts", () => {
    expect(validateUrl("https://youtu.be/dQw4w9WgXcQ")).toBeNull();
    expect(validateUrl("https://www.youtube.com/watch?v=dQw4w9WgXcQ")).toBeNull();
    expect(validateUrl("https://m.youtube.com/watch?v=dQw4w9WgXcQ")).toBeNull();
  });
  it("rejects non-YouTube hosts", () => {
    expect(validateUrl("https://example.com/video")).toBe(
      "Only YouTube video links are supported.",
    );
    expect(validateUrl("https://notyoutu.be/x")).toBe(
      "Only YouTube video links are supported.",
    );
  });
});

describe("validateFile", () => {
  it("requires a file", () => {
    expect(validateFile(null)).toBe("Choose a video file to upload.");
  });
  it("accepts allowed extensions case-insensitively", () => {
    for (const name of ["clip.mp4", "clip.MOV", "clip.avi", "clip.mkv", "clip.webm"]) {
      expect(validateFile(new File([new Uint8Array([1])], name))).toBeNull();
    }
  });
  it("rejects other extensions", () => {
    expect(validateFile(new File([new Uint8Array([1])], "notes.txt"))).toContain(
      "Choose an MP4",
    );
    expect(validateFile(new File([new Uint8Array([1])], "noextension"))).toContain(
      "Choose an MP4",
    );
  });
  it("rejects empty files", () => {
    expect(validateFile(new File([], "clip.mp4"))).toBe("The selected file is empty.");
  });
});

describe("settings bounds", () => {
  it("accepts duration within bounds", () => {
    expect(validateDuration(String(DURATION_MIN_SECONDS))).toBeNull();
    expect(validateDuration("60")).toBeNull();
    expect(validateDuration(String(DURATION_MAX_SECONDS))).toBeNull();
  });
  it("rejects out-of-range and non-integer durations", () => {
    expect(validateDuration("29")).toContain("Duration must be between");
    expect(validateDuration("91")).toContain("Duration must be between");
    expect(validateDuration("")).toBe("Target duration is required.");
    expect(validateDuration("abc")).toContain("whole number");
    expect(validateDuration("60.5")).toContain("whole number");
  });
  it("accepts clip counts within bounds", () => {
    expect(validateClipCount(String(CLIP_COUNT_MIN))).toBeNull();
    expect(validateClipCount("4")).toBeNull();
    expect(validateClipCount(String(CLIP_COUNT_MAX))).toBeNull();
  });
  it("rejects out-of-range and non-integer clip counts", () => {
    expect(validateClipCount("0")).toContain("Clip count must be between");
    expect(validateClipCount("11")).toContain("Clip count must be between");
    expect(validateClipCount("")).toBe("Number of clips is required.");
    expect(validateClipCount("x")).toContain("whole number");
  });
});

describe("validateForm", () => {
  it("passes a complete YouTube form", () => {
    expect(validateForm(baseForm())).toEqual({});
  });
  it("validates only YouTube fields for the URL path", () => {
    const errors = validateForm(baseForm({ url: "", authorized: false }));
    expect(errors.url).toBe("Enter a video URL.");
    expect(errors.authorized).toBe(
      "Confirm you are authorized to use this video.",
    );
    expect(errors.file).toBeUndefined();
  });
  it("validates only file fields for the upload path", () => {
    const errors = validateForm(
      baseForm({ sourceType: "upload", url: "", authorized: false, file: null }),
    );
    expect(errors.file).toBe("Choose a video file to upload.");
    expect(errors.url).toBeUndefined();
    expect(errors.authorized).toBeUndefined();
  });
  it("collects settings and name errors together", () => {
    const errors = validateForm(
      baseForm({
        name: "",
        settings: { ...defaultSettings(), targetDurationSeconds: "5", clipCount: "99" },
      }),
    );
    expect(errors.name).toBe("Project name is required.");
    expect(errors.targetDurationSeconds).toContain("Duration must be between");
    expect(errors.clipCount).toContain("Clip count must be between");
  });
});

describe("mapApiErrorToFields", () => {
  it("maps 422 detail locations to fields", () => {
    const error = new ApiError(422, "Request validation failed.", "VALIDATION_ERROR", null, false, [
      { location: ["body", "name"], message: "Field required", type: "missing" },
      { location: ["body", "url"], message: "URL is invalid", type: "value_error" },
    ]);
    expect(mapApiErrorToFields(error)).toEqual({
      name: "Field required",
      url: "URL is invalid",
    });
  });
  it("maps query filename details to the file field", () => {
    const error = new ApiError(422, "Request validation failed.", "VALIDATION_ERROR", null, false, [
      { location: ["query", "filename"], message: "Field required", type: "missing" },
    ]);
    expect(mapApiErrorToFields(error)).toEqual({ file: "Field required" });
  });
  it("maps transport error codes to source fields", () => {
    expect(
      mapApiErrorToFields(new ApiError(400, "Host is not allowed.", "SSRF_BLOCKED")),
    ).toEqual({ url: "Host is not allowed." });
    expect(
      mapApiErrorToFields(new ApiError(400, "Bad container.", "UPLOAD_INVALID")),
    ).toEqual({ file: "Bad container." });
    expect(
      mapApiErrorToFields(new ApiError(413, "Too large.", "UPLOAD_TOO_LARGE")),
    ).toEqual({ file: "Too large." });
  });
  it("returns nothing for form-level errors", () => {
    expect(
      mapApiErrorToFields(new ApiError(503, "Queue full.", "QUEUE_FULL")),
    ).toEqual({});
    expect(mapApiErrorToFields(new ApiError(500, "Boom."))).toEqual({});
  });
});
