const { chromium, expect } = require("@playwright/test");
const AxeBuilder = require("@axe-core/playwright").default;
const fs = require("node:fs"),
  crypto = require("node:crypto");
const root = "../../proof/";
(async () => {
  const browser = await chromium.launch(
    process.env.MX_SPKI
      ? {
          args: [
            "--ignore-certificate-errors-spki-list=" + process.env.MX_SPKI,
          ],
        }
      : {},
  );
  const ctx = await browser.newContext({
    baseURL: process.env.MX_SPKI
      ? "https://localhost:20443"
      : "http://127.0.0.1:3501",
    viewport: { width: 1440, height: 960 },
  });
  const page = await ctx.newPage();
  page.setDefaultTimeout(90000);
  const click = (name, role = "button") =>
    page.getByRole(role, { name, exact: true }).click();
  const fill = (name, text) =>
    page.getByLabel(name, { exact: true }).fill(text);
  const shot = async (name) => {
    await page.screenshot({ path: root + name + ".png", fullPage: true });
    console.log(name, "captured");
  };
  const axe = async (name) => {
    const r = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    fs.writeFileSync(
      root + name + "-axe.json",
      JSON.stringify(
        {
          passes: r.passes.map((x) => x.id),
          violations: r.violations.map((x) => [
            x.id,
            x.nodes.map((n) => n.target),
          ]),
        },
        null,
        2,
      ),
    );
    console.log(
      name,
      "axe issues",
      r.violations.map((x) => x.id),
    );
  };
  page.on("response", (r) => {
    if (r.url().includes("/backend/"))
      console.log(
        r.request().method(),
        r.url().split("/backend/")[1].split("?")[0],
        r.status(),
      );
  });
  try {
    await page.goto("/auth");
    await fill("Email address", "lab-" + Date.now() + "@example.test");
    await fill("Password", crypto.randomBytes(24).toString("hex"));
    await fill("Workspace name", "Routing lab");
    await click("Create workspace");
    await click("Intelligence Studio", "link");
    await fill("Dataset name", "Local short answers");
    const data = JSON.parse(fs.readFileSync(root + "dataset.json"));
    await page.locator("input[type=file]").setInputFiles({
      name: "observations.json",
      mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify(data)),
    });
    await click("Import dataset");
    await expect(
      page.getByText("Dataset imported.", { exact: true }),
    ).toBeVisible();
    await shot("studio");
    await click("Adaptive routing", "link");
    await page.locator('select[name="dataset"]').selectOption({ index: 1 });
    await click("Start background training");
    await click("Activate / roll back");
    await expect(
      page.getByRole("button", { name: "Active", exact: true }),
    ).toBeVisible();
    for (const [name, text] of [
      ["abstain", "Calculate 988 times 726."],
      [
        "eligible",
        "Extract only the version in release atlas@4.7.2 from the tag. Give only the answer, no explanation.",
      ],
    ]) {
      await fill("Prompt", text);
      await click("Explain selection");
      await expect(
        page.getByRole("heading", {
          name: name === "eligible" ? /Selected:/ : "No eligible model",
        }),
      ).toBeVisible();
      await shot(name);
    }
    await axe("routing");
    await page.setViewportSize({ width: 820, height: 1180 });
    await shot("tablet");
    await page.setViewportSize({ width: 1440, height: 960 });
    if (process.env.CAPTURE_ONLY) return;
    await click("Playground", "link");
    await page.getByLabel("Primary model").selectOption("auto");
    await page
      .getByLabel("Comparison model")
      .selectOption("ollama/qwen2.5:1.5b");
    await expect(page.getByLabel("Primary model")).toHaveValue("auto");
    await fill(
      "Prompt",
      "Extract only the version in release atlas@4.7.2 from the tag. Give only the answer, no explanation.",
    );
    await click("Run prompt");
    await expect(
      page.getByText("Response received", { exact: true }),
    ).toHaveCount(2, { timeout: 110000 });
    await expect(page.getByText(/Auto → ollama\//)).toBeVisible();
    await click("Save conversation");
    await expect(page.getByRole("status")).toContainText("Conversation saved");
    await shot("comparison");
    await axe("playground");
    await click("Overview", "link");
    await page.waitForLoadState("networkidle");
    await shot("overview");
    await page.setViewportSize({ width: 390, height: 844 });
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(390);
    await shot("mobile");
    await page.goto("/models");
    await page.waitForLoadState("networkidle");
    await shot("marketplace");
    await page.setViewportSize({ width: 1440, height: 960 });
    await click("Use light theme");
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
    await shot("light");
    await axe("marketplace");
    console.log("PASS");
  } catch (e) {
    await page.screenshot({ path: "../../ui-failure.png", fullPage: true });
    console.error(e);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();
