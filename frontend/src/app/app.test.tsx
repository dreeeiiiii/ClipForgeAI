import { renderToStaticMarkup } from "react-dom/server";
import { StaticRouter } from "react-router-dom/server";
import { describe, expect, it } from "vitest";
import { App } from "./app";
import { Providers } from "./providers";

describe("foundation layout", () => {
  it("renders navigation and honest empty state", () => {
    const html = renderToStaticMarkup(<StaticRouter location="/"><Providers><App /></Providers></StaticRouter>);
    expect(html).toContain("Your local editing workspace");
    expect(html).toContain("Skip to content");
    expect(html).toContain('aria-label="Main navigation"');
    expect(html).toContain("arrive in later phases");
  });
  it("routes to diagnostics", () => {
    const html = renderToStaticMarkup(<StaticRouter location="/settings/diagnostics"><Providers><App /></Providers></StaticRouter>);
    expect(html).toContain("Reading hardware");
    expect(html).not.toContain("Your local editing workspace");
  });
  it("routes to the new project page", () => {
    const html = renderToStaticMarkup(<StaticRouter location="/projects/new"><Providers><App /></Providers></StaticRouter>);
    expect(html).toContain("New project");
    expect(html).toContain("Project name");
    expect(html).toContain("Create project");
    expect(html).not.toContain("Your local editing workspace");
  });
  it("offers the new project entry point from the dashboard", () => {
    const html = renderToStaticMarkup(<StaticRouter location="/"><Providers><App /></Providers></StaticRouter>);
    expect(html).toContain('href="/projects/new"');
    expect(html).toContain("Start a project");
  });
});
