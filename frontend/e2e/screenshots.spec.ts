import { expect, test } from "@playwright/test";
import { mkdirSync } from "node:fs";
import path from "node:path";

// Captures the documented screens into docs/screenshots. Run with P04_API_KEY and P04_SCREENSHOTS=1.
const apiKey = process.env.P04_API_KEY || "";
const outDir = process.env.P04_SCREENSHOT_DIR || path.resolve(process.cwd(), "../docs/screenshots");
test.skip(process.env.P04_SCREENSHOTS !== "1", "screenshot capture is opt-in");

async function connect(page: import("@playwright/test").Page) {
  await page.goto("/");
  await page.getByLabel("API key").fill(apiKey);
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByText("Connected workspace")).toBeVisible();
}

test("capture screenshots", async ({ page }) => {
  if (!apiKey) throw new Error("P04_API_KEY is required for screenshot capture");
  mkdirSync(outDir, { recursive: true });
  await page.setViewportSize({ width: 1440, height: 1100 });
  await connect(page);

  await page.getByRole("radio", { name: /Stable build/ }).click();
  await page.getByRole("button", { name: "Run evaluation" }).click();
  await expect(page.getByLabel("Pass and fail by category")).toBeVisible({ timeout: 20000 });
  await expect(page.getByRole("list", { name: "Scenario results" }).getByRole("listitem")).toHaveCount(29, { timeout: 20000 });
  await page.screenshot({ path: path.join(outDir, "evaluation-lab-stable.png"), fullPage: true });

  await page.getByRole("radio", { name: /Candidate/ }).click();
  await page.getByRole("button", { name: "Run evaluation" }).click();
  await expect(page.getByLabel("Regression diff")).toContainText("regression", { timeout: 20000 });
  await page.screenshot({ path: path.join(outDir, "regression-diff.png"), fullPage: true });

  await page.getByRole("button", { name: "Run History" }).click();
  await page.screenshot({ path: path.join(outDir, "run-history.png"), fullPage: true });

  await page.getByRole("button", { name: "About this Project" }).click();
  await page.screenshot({ path: path.join(outDir, "knowledge-base.png"), fullPage: true });

  await page.getByRole("button", { name: "Check My Understanding" }).click();
  await page.screenshot({ path: path.join(outDir, "check-my-understanding.png"), fullPage: true });

  await page.getByRole("button", { name: "API Explorer" }).click();
  await expect(page.getByText("/api/v1/eval-runs").first()).toBeVisible();
  await page.screenshot({ path: path.join(outDir, "api-explorer.png"), fullPage: true });
});
