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
