import { expect, test } from "@playwright/test";

function minimalMp4(): Buffer {
  const header = Buffer.alloc(16);
  header.writeUInt32BE(16, 0);
  header.write("ftyp", 4);
  header.write("isom", 8);
  header.write("isom", 12);
  return Buffer.concat([header, Buffer.alloc(256)]);
}

test("new project page offers both source paths with inline validation", async ({ page }) => {
  await page.goto("/");
  const navigation = page.getByRole("navigation", { name: "Main navigation" });
  await navigation.getByRole("link", { name: "New project", exact: true }).click();
  await expect(page.getByRole("heading", { name: "New project" })).toBeVisible();
  await expect(page.getByRole("complementary", { name: "Import permissions" })).toContainText(
    "Import only videos you own or are authorized to use.",
  );
  await expect(page.getByLabel("Video URL")).toBeVisible();

  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Project name is required" })).toBeVisible();
  await expect(page.getByRole("alert").filter({ hasText: "Enter a video URL" })).toBeVisible();
  await expect(
    page.getByRole("alert").filter({ hasText: "Confirm you are authorized to use this video." }),
  ).toBeVisible();

  await page.getByRole("radio", { name: "Local upload" }).check();
  await expect(page.getByLabel("Video file")).toBeVisible();
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Choose a video file to upload." })).toBeVisible();

  await page.getByRole("radio", { name: "YouTube URL" }).check();
  await expect(page.getByLabel("Video URL")).toBeVisible();
});

test("upload path creates a project and registers the source", async ({ page }) => {
  await page.goto("/projects/new");
  await page.getByLabel("Project name").fill("E2E Upload Project");
  await page.getByRole("radio", { name: "Local upload" }).check();
  await page.getByLabel("Video file").setInputFiles({
    name: "clip.mp4",
    mimeType: "video/mp4",
    buffer: minimalMp4(),
  });
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByRole("heading", { name: "Project created" })).toBeVisible();
  await expect(page.getByText("E2E Upload Project")).toBeVisible();
  await expect(page.getByText("Uploaded clip.mp4")).toBeVisible();
  await expect(page.getByText("Target duration", { exact: true })).toBeVisible();
});

test("youtube path queues an import job", async ({ page }) => {
  await page.goto("/projects/new");
  await page.getByLabel("Project name").fill("E2E URL Project");
  await page.getByLabel("Video URL").fill("https://youtu.be/dQw4w9WgXcQ");
  await page.getByLabel("I own this video or have permission to import it.").check();
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByRole("heading", { name: "Project created" })).toBeVisible();
  await expect(page.getByText(/Import job queued \(job_/)).toBeVisible();
  await expect(page.getByText("queued", { exact: true })).toBeVisible();
});
