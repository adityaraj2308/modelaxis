const { chromium, expect } = require("@playwright/test");
const AxeBuilder = require("@axe-core/playwright").default;
const { execFileSync } = require("node:child_process");
const crypto = require("node:crypto"),
  fs = require("node:fs");
(async () => {
  const secure = process.env.MX_CONTAINER === "1";
  const origin = secure ? "https://localhost:20443" : "http://127.0.0.1:3501";
  const b = await chromium.launch(
    secure
      ? {
          args: [
            "--ignore-certificate-errors-spki-list=" + process.env.MX_SPKI,
          ],
        }
      : {},
  );
  try {
    const ctx = await b.newContext({
      baseURL: origin,
      viewport: { width: 1440, height: 980 },
    });
    const page = await ctx.newPage();
    page.setDefaultTimeout(60000);
    const post = async (path, data) =>
      ctx.request.post("/backend/api/" + path, {
        data,
        headers: { Origin: origin },
      });
    const auth = {
      email: "operator-" + Date.now() + "@example.test",
      password: crypto.randomBytes(24).toString("hex"),
      workspace: "Local operations " + crypto.randomUUID(),
    };
    expect((await post("auth/register", auth)).status()).toBe(201);
    expect(
      (await ctx.request.get("/backend/api/admin/operations")).status(),
    ).toBe(403);
    console.log("ordinary user blocked");
    const seed = crypto.randomBytes(20);
    let bits = [...seed].map((x) => x.toString(2).padStart(8, "0")).join("");
    const encoded = bits
      .match(/.{5}/g)
      .map((x) => "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"[parseInt(x, 2)])
      .join("");
    const role = (args) =>
      secure
        ? execFileSync(
            "docker",
            [
              "--context",
              "desktop-linux",
              "exec",
              "-i",
              "mxdef16-api-1",
              "python",
              "-m",
              "app.admin",
              auth.email,
              ...(args.length ? args : ["--enroll"]),
            ],
            { input: args.length ? "" : encoded + "\n" },
          )
        : execFileSync("python", ["-m", "app.admin", auth.email, ...args], {
            cwd: "../backend",
          });
    role([]);
    try {
      expect(
        (await ctx.request.get("/backend/api/admin/operations")).status(),
      ).toBe(401);
      expect((await post("auth/login", auth)).status()).toBe(200);
      await page.goto("/operator");
      if (secure) {
        await page.getByLabel("Authenticator code").waitFor();
        const stamp = Buffer.alloc(8);
        stamp.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000)));
        const digest = crypto.createHmac("sha1", seed).update(stamp).digest();
        const code = String(
          (digest.readUInt32BE(digest[19] & 15) & 0x7fffffff) % 1000000,
        ).padStart(6, "0");
        await page.getByLabel("Authenticator code").fill(code);
        const unlocked = page.waitForResponse(r => r.url().endsWith("/admin/unlock") && r.request().method()==="POST");
        await page.getByRole("button", { name: "Unlock console" }).click();
        expect((await unlocked).status()).toBe(200);
        await page.getByLabel("Search accounts and workspaces").fill(auth.email);
        await page.getByRole("button",{name:"Search",exact:true}).click();
        await page
          .getByText("Platform administrator", { exact: true })
          .first()
          .waitFor();
        expect((await post("admin/unlock", { code })).status()).toBe(403);
        console.log("MFA verified and replay rejected");
      }
      const click = (name) =>
        page.getByRole("button", { name, exact: true }).first().click();
      const shot = async (name) =>
        page.screenshot({ path: "../../ui/" + name + ".png", fullPage: true });
      await page
        .getByText("Platform administrator", { exact: true })
        .first()
        .waitFor();
      await shot("admin-users");
      await click("Workspaces");
      await page
        .getByPlaceholder("Search email or workspace")
        .fill(auth.workspace);
      await Promise.all([
        page.waitForResponse(
          (r) =>
            r.url().includes("&q=Local") && r.status() === 200,
        ),
        click("Search"),
      ]);
      const ownRow = page
        .locator(".oprow")
        .filter({ has: page.getByText(auth.workspace, { exact: true }) });
      await expect(ownRow).toHaveCount(1);

      for (const action of ["Suspend", "Restore"]) {
        await ownRow.getByRole("button", { name: action, exact: true }).click();
        await expect(page.getByRole("dialog")).toContainText(auth.workspace);
        await page.getByLabel("Administrator password").fill(auth.password);
        await click("Confirm change");
        await ownRow
          .getByRole("button", {
            name: action === "Suspend" ? "Restore" : "Suspend",
            exact: true,
          })
          .first()
          .waitFor();
        console.log(action, "confirmed");
        await shot("admin-" + action);
      }
      await click("Models");
      const version="lab-"+Date.now();
      await page.getByText("Register provider model",{exact:true}).click();
      for (const [field,value] of Object.entries({name:version,input_micros:"1",output_micros:"2",confirm:"openai/"+version,password:auth.password})) {
        await page.locator("details form input[name="+field+"]").fill(value);
      }
      await click("Register suspended model");
      await expect(page.getByText("openai/"+version,{exact:true})).toBeVisible();
      await expect(page.locator("details input[name=password]")).toHaveValue("");
      await page.getByText("Register provider model",{exact:true}).click();
      console.log("registered suspended model");
      await shot("admin-models");
      const a = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
        .analyze();
      fs.writeFileSync(
        "../../ui/ops-axe.json",
        JSON.stringify(
          a.violations.map((x) => [x.id, x.nodes.map((n) => n.target)]),
        ),
      );
      for (const s of ["Health", "Qualification", "Policies", "Subscriptions", "Billing"]) {
        await click(s);
        await shot("admin-" + s);
      }
      await click("Events");
      await shot("audit");
      await page.setViewportSize({ width: 390, height: 844 });
      await click("Providers");
      await shot("admin-mobile");
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(390);
    } finally {
      role(["--revoke"]);
    }
    expect(
      (await ctx.request.get("/backend/api/admin/operations")).status(),
    ).toBe(401);
    console.log("revoked and denied");
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
