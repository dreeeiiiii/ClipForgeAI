import { renderToStaticMarkup } from "react-dom/server";
import { StaticRouter } from "react-router-dom/server";
import { describe, expect, it } from "vitest";
import { Providers } from "../../../app/providers";
import { NewProjectPage } from "./page";

function renderPage() {
  return renderToStaticMarkup(
    <StaticRouter location="/projects/new">
      <Providers>
        <NewProjectPage />
      </Providers>
    </StaticRouter>,
  );
}

describe("new project page", () => {
  it("shows both source paths with the authorization notice", () => {
    const html = renderPage();
    expect(html).toContain("New project");
    expect(html).toContain("YouTube URL");
    expect(html).toContain("Local upload");
    expect(html).toContain(
      "Import only videos you own or are authorized to use.",
    );
    expect(html).toContain('id="source-url"');
    expect(html).toContain('id="source-authorized"');
    expect(html).toContain('name="source-type"');
  });
  it("shows project name and clip settings fields", () => {
    const html = renderPage();
    expect(html).toContain('id="project-name"');
    expect(html).toContain('id="setting-duration"');
    expect(html).toContain('id="setting-clip-count"');
    expect(html).toContain('id="setting-language"');
    expect(html).toContain('id="setting-profile"');
    expect(html).toContain('id="setting-export"');
    expect(html).toContain("Create project");
  });
  it("states that settings persistence is not available yet", () => {
    const html = renderPage();
    expect(html).toContain("Saving project defaults arrives");
  });
});
