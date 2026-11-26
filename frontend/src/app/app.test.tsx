import { renderToStaticMarkup } from "react-dom/server";
import { StaticRouter } from "react-router-dom/server";
import { describe, expect, it } from "vitest";
import { App } from "./app";

describe("foundation layout", () => {
  it("renders navigation and honest empty state", () => {
    const html = renderToStaticMarkup(<StaticRouter location="/"><App /></StaticRouter>);
    expect(html).toContain("Your local editing workspace");
    expect(html).toContain("Skip to content");
    expect(html).toContain('aria-label="Main navigation"');
    expect(html).toContain("arrive in later phases");
  });
  it("routes to diagnostics", () => {
    const html = renderToStaticMarkup(<StaticRouter location="/settings/diagnostics"><App /></StaticRouter>);
    expect(html).toContain("Hardware reporting");
    expect(html).not.toContain("Your local editing workspace");
  });
});
