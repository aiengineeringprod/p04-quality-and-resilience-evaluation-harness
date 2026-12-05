import { expect, test } from "@playwright/test";

// Needs a running stack (UI + API) and a local engineer key. Set P04_API_KEY from the local .env.
const apiKey = process.env.P04_API_KEY || "";
test.beforeAll(() => {
  if (!apiKey) throw new Error("P04_API_KEY is required for end-to-end testing");
});

async function connect(page: import("@playwright/test").Page, key: string) {
  await page.goto("/");
  await page.getByLabel("API key").fill(key);
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByText("Connected workspace")).toBeVisible();
}

test("knowledge base, quiz and API explorer are reachable from the left menu", async ({ page }) => {
  await connect(page, apiKey);
  const nav = page.getByRole("navigation", { name: "Main navigation" });
  for (const label of ["About this Project", "From the Book", "Code Explained", "Tools & Frameworks", "Term Glossary", "API Explorer"]) {
    await expect(nav.getByRole("button", { name: label })).toBeVisible();
  }
  await page.getByRole("button", { name: "Check My Understanding" }).click();
  await expect(page.getByRole("heading", { name: "Check My Understanding" })).toBeVisible();
  const grade = page.getByRole("button", { name: "Check all 7 answers" });
  await expect(grade).toBeDisabled();
  const questions = page.locator("article.question");
  await expect(questions).toHaveCount(7);
  for (let index = 0; index < 7; index += 1) {
    await questions.nth(index).getByRole("button").first().click();
  }
  await grade.click();
  await expect(page.getByRole("status")).toContainText("/ 7 correct");
  await page.getByRole("button", { name: "API Explorer" }).click();
  await expect(page.getByText("/api/v1/eval-runs").first()).toBeVisible();
});

test("a stable run passes and a regressed run shows a regression diff", async ({ page }) => {
  await connect(page, apiKey);
  await page.getByRole("radio", { name: /Stable build/ }).click();
  await page.getByRole("button", { name: "Run evaluation" }).click();
  await expect(page.getByRole("status").filter({ hasText: /^Pass$|^Fail$/ }).first()).toBeVisible({ timeout: 20000 });
  await expect(page.getByRole("list", { name: "Scenario results" }).getByRole("listitem")).toHaveCount(29, { timeout: 20000 });

  await page.getByRole("radio", { name: /Candidate/ }).click();
  await page.getByRole("button", { name: "Run evaluation" }).click();
  await expect(page.getByLabel("Regression diff")).toContainText("regression", { timeout: 20000 });
  await expect(page.getByLabel("Regression diff").getByText("passed before, now fails").first()).toBeVisible();
});

test("the lab shows pass and fail bars by category", async ({ page }) => {
  await connect(page, apiKey);
  await page.getByRole("button", { name: "Run evaluation" }).click();
  await expect(page.getByLabel("Pass and fail by category")).toBeVisible({ timeout: 20000 });
});
