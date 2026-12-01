import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError } from "./api";

afterEach(() => vi.unstubAllGlobals());
describe("single API boundary", () => {
  it("uses the versioned route, cancellation signal and local-request header", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: "ok", database: "ok" })));
    vi.stubGlobal("fetch", fetcher);
    const controller = new AbortController();
    expect(await api.health(controller.signal)).toEqual({ status: "ok", database: "ok" });
    expect(fetcher).toHaveBeenCalledWith("/api/v1/health", expect.objectContaining({ signal: controller.signal, headers: expect.objectContaining({ "X-Requested-With": "clipforge" }) }));
  });
  it("surfaces API error messages", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: { message: "Database unavailable" } }), { status: 503 })));
    await expect(api.health()).rejects.toThrow("Database unavailable");
  });
  it("handles non-JSON errors", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("unavailable", { status: 502 })));
    await expect(api.health()).rejects.toBeInstanceOf(ApiError);
  });
});

describe("project and ingestion calls", () => {
  it("creates a project with a JSON body and the local-request header", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "prj_1", name: "Demo" }), { status: 201 }));
    vi.stubGlobal("fetch", fetcher);
    const project = await api.createProject("Demo");
    expect(project).toEqual({ id: "prj_1", name: "Demo" });
    expect(fetcher).toHaveBeenCalledWith("/api/v1/projects", expect.objectContaining({
      method: "POST",
      body: JSON.stringify({ name: "Demo" }),
      headers: expect.objectContaining({ "Content-Type": "application/json", "X-Requested-With": "clipforge" }),
    }));
  });
  it("uploads raw bytes with the extension-derived content type and filename query", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: "src_1" }), { status: 201 }));
    vi.stubGlobal("fetch", fetcher);
    const file = new File([new Uint8Array([1, 2, 3])], "my clip.mp4");
    await api.uploadSource("prj_1", file);
    expect(fetcher).toHaveBeenCalledWith(
      "/api/v1/projects/prj_1/sources?filename=my%20clip.mp4",
      expect.objectContaining({
        method: "POST",
        body: file,
        headers: expect.objectContaining({ "Content-Type": "video/mp4" }),
      }),
    );
  });
  it("rejects unsupported upload extensions before calling fetch", async () => {
    const fetcher = vi.fn();
    vi.stubGlobal("fetch", fetcher);
    const file = new File([new Uint8Array([1])], "notes.txt");
    await expect(api.uploadSource("prj_1", file)).rejects.toBeInstanceOf(ApiError);
    expect(fetcher).not.toHaveBeenCalled();
  });
  it("submits YouTube imports as acknowledged JSON", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ job_id: "job_1", project_id: "prj_1", status: "queued" }), { status: 202 }));
    vi.stubGlobal("fetch", fetcher);
    const job = await api.submitYoutubeImport("prj_1", {
      url: "https://youtu.be/dQw4w9WgXcQ",
      authorized: true,
      notice_version: "2026-12-01-v1",
    });
    expect(job.status).toBe("queued");
    expect(fetcher).toHaveBeenCalledWith("/api/v1/projects/prj_1/sources", expect.objectContaining({
      method: "POST",
      body: JSON.stringify({ kind: "youtube", url: "https://youtu.be/dQw4w9WgXcQ", authorized: true, notice_version: "2026-12-01-v1" }),
      headers: expect.objectContaining({ "Content-Type": "application/json" }),
    }));
  });
  it("keeps structured error code, hint and detail for inline rendering", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({
      error: {
        code: "VALIDATION_ERROR",
        message: "Request validation failed.",
        hint: "Correct the indicated fields and retry.",
        retryable: false,
        detail: [{ location: ["body", "name"], message: "Field required", type: "missing" }],
      },
    }), { status: 422 })));
    const caught: unknown = await api.createProject("").catch((error: unknown) => error);
    expect(caught).toBeInstanceOf(ApiError);
    const error = caught as ApiError;
    expect(error.status).toBe(422);
    expect(error.code).toBe("VALIDATION_ERROR");
    expect(error.hint).toBe("Correct the indicated fields and retry.");
    expect(error.detail).toEqual([{ location: ["body", "name"], message: "Field required", type: "missing" }]);
  });
});
