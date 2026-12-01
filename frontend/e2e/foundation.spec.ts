import { expect, test } from "@playwright/test";

test("navigate the live foundation and keep resources visible while scrolling", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Your local editing workspace" })).toBeVisible();
  await expect(page.getByRole("complementary", { name: "Import permissions" })).toContainText("Import only videos you own or are authorized to use.");
  await expect(page.getByRole("status").filter({ hasText: "API ok / database ok" })).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "Available RAM" })).toBeVisible();
  const navigation = page.getByRole("navigation", { name: "Main navigation" });
  await page.getByRole("button", { name: "Navigation", exact: true }).click();
  await expect(navigation).toBeHidden();
  await page.getByRole("button", { name: "Navigation", exact: true }).click();
  await expect(navigation).toBeVisible();
  await navigation.getByRole("link", { name: "Diagnostics", exact: true }).click();
  await expect(page.getByRole("heading", { name: "System diagnostics" })).toBeVisible();
  await expect(page.getByText("Usable RAM", { exact: true })).toBeVisible({ timeout: 30_000 });
  const bar = page.locator(".statusbar");
  const before = await bar.boundingBox();
  expect(before).not.toBeNull();
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await expect(bar).toBeInViewport();
  const after = await bar.boundingBox();
  if (!before || !after) throw new Error("Resource bar is not rendered");
  expect(after.y).toBeCloseTo(before.y, 0);
  expect(after.y + after.height).toBeLessThanOrEqual(1001);
});

test("API boundaries return structured errors and do not fall through to HTML", async ({ request }) => {
  const invalid = await request.get("/api/v1/events", { headers: { "Last-Event-ID": "-1" } });
  expect(invalid.status()).toBe(422);
  expect((await invalid.json()).error.code).toBe("VALIDATION_ERROR");
  const foreign = await request.get("/api/v1/health", { headers: { Origin: "https://foreign.example" } });
  expect(foreign.status()).toBe(400);
  expect((await foreign.json()).error.code).toBe("INVALID_ORIGIN");
  const missing = await request.get("/api/v1/missing");
  expect(missing.status()).toBe(404);
  expect((await missing.json()).error.code).toBe("NOT_FOUND");
});
