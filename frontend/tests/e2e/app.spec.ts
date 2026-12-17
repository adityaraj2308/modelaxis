import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("public navigation, keyboard palette, themes and mobile layout", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Every model. One axis." }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/home-desktop.png",
    fullPage: true,
  });
  const accessibility = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  expect(accessibility.violations).toEqual([]);
  await page.keyboard.press("Control+k");
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByRole("textbox", { name: "Find a page" }).fill("catalogue");
  await page.getByRole("button", { name: "Model catalogue" }).click();
  await expect(
    page.getByRole("heading", { name: "Find your next model." }),
  ).toBeVisible();
  await page
    .getByRole("textbox", { name: "Search models" })
    .fill("not-a-model");
  await expect(
    page.getByRole("heading", { name: "No matching models" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Use light theme" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.goto("/");
  expect(
    (await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze())
      .violations,
  ).toEqual([]);
  await page.screenshot({
    path: "test-results/home-light.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 820, height: 1180 });
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
    .toBeLessThanOrEqual(820);
  await page.screenshot({ path: "test-results/tablet.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Use dark theme" }).click();
  await expect(page.locator("body")).toHaveJSProperty("scrollWidth", 390);
  await page.getByRole("button", { name: "Toggle menu" }).click();
  await expect(
    page.getByRole("navigation", { name: "Main navigation" }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/home-mobile.png",
    fullPage: true,
  });
});

test("register, create and revoke a key, compare streams and save history", async ({
  page,
}) => {
  await page.goto("/auth");
  await page
    .getByLabel("Email address")
    .fill(`browser-${Date.now()}@example.com`);
  await page
    .getByLabel("Password", { exact: true })
    .fill("A long test password 42");
  await page.getByLabel("Workspace name").fill("Browser verification");
  await page
    .getByRole("button", { name: "Create workspace", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Workspace overview" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Your first request starts here." }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/console-empty.png",
    fullPage: true,
  });
  expect(
    (await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze())
      .violations,
  ).toEqual([]);
  await page.getByRole("link", { name: "API keys", exact: true }).click();
  await page.getByLabel("Key name").fill("Browser test key");
  await page.getByRole("button", { name: "Create key", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Your new API key" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Revoke", exact: true }).click();
  await expect(
    page.getByRole("cell", { name: "Revoked", exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Playground", exact: true }).click();
  await page
    .getByLabel("Prompt", { exact: true })
    .fill("This prompt is for a browser test only.");
  await page.getByRole("button", { name: "Run prompt" }).click();
  await expect(
    page.getByText("Browser test fixture. This is not a real model response.", {
      exact: true,
    }),
  ).toHaveCount(2);
  await page.getByRole("button", { name: "Save conversation" }).click();
  await expect(page.getByRole("status")).toContainText("Conversation saved");
  await page.screenshot({
    path: "test-results/playground-fixture.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "History", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Saved conversations" }),
  ).toBeVisible();
  await page
    .locator("summary")
    .filter({ hasText: "This prompt is for a browser test only." })
    .click();
  await expect(
    page.getByRole("button", { name: "Delete conversation" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Delete conversation" }).click();
  await expect(
    page.getByRole("heading", { name: "Keep the conversations that matter." }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Activity", exact: true }).click();
  await expect(
    page.getByRole("cell", { name: "success", exact: true }),
  ).toHaveCount(2);
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.locator("body")).toHaveJSProperty("scrollWidth", 390);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/auth/);
});
