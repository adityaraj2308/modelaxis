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
  try {
    await page.goto("/auth");
    await fill("Email address", "lab-" + Date.now() + "@example.test");
    await fill("Password", crypto.randomBytes(24).toString("hex"));
    await fill("Workspace name", "Routing lab");
    await click("Create workspace");
    await click("Playground", "link");
    await page.getByLabel("Primary model").selectOption("smart");
    await page.getByLabel("Comparison model").selectOption("");
    for (const prompt of ["Convert 3 hours to minutes.", "Add 20 to your previous answer. Return the number."]) {
      await fill("Prompt", prompt);
      const pending = page.waitForRequest(r => r.method() === "POST" && r.url().includes("chat/completions"));
      await click("Run prompt");
      const request = await pending;
      const body = request.postDataJSON();
      expect(body.stream).toBe(true);
      console.log(body.messages);
      const response = await request.response();
      expect(response.headers()["content-type"]).toContain("text/event-stream");
      await expect(page.getByText("Response received", {exact:true})).toBeVisible({timeout:90000});
      if (prompt.startsWith("Convert")) {
        await click("Ask a follow-up");
      } else {
        expect(body.messages[1].content).toBe("180");
        await expect(page.getByText("200", { exact: true })).toBeVisible();
        await shot("follow-up");
        await click("Save conversation");
        await expect(page.getByRole("status")).toContainText("Conversation saved");
        await click("New thread");
      }
    }
    await click("API keys","link");
    await fill("Key name","Browser integration");
    await click("Create key");
    const key = await page.locator(".key-reveal code").innerText();
    const external = await require("@playwright/test").request.newContext({
      baseURL:"https://localhost:20443",
      extraHTTPHeaders:{Authorization:"Bearer "+key},
    });
    const ask=()=>external.post("/v1/chat/completions",{data:{model:"smart",temperature:0,messages:[{role:"user",content:"Compute 25 + 37."}]}});
    const ok = await ask();
    expect(ok.status()).toBe(200);
    expect((await ok.json()).choices[0].message.content).toBe("62");
    await click("Revoke");
    await expect(page.getByText("Revoked",{exact:true})).toBeVisible();
    expect((await ask()).status()).toBe(401);
    await external.dispose();
    console.log("Key authorized external request and rejected after revocation");
    console.log("PASS");
  } catch (e) {

    console.error(e);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();
