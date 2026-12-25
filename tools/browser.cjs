const { chromium } = require("playwright"),
  { spawn } = require("child_process"),
  crypto = require("crypto");
const password = crypto.randomUUID(),
  origin = "http://127.0.0.1:8000";
const server = spawn(
  process.env.PYTHON || "../.venv/Scripts/python.exe",
  ["devbrowser.py"],
  {
    cwd: "backend",
    env: { ...process.env, TEST_PASS: password },
    windowsHide: true,
  },
);
(async () => {
  let browser;
  try {
    await new Promise((resolve, reject) => {
      server.stderr.on("data", (d) => {
        if (String(d).includes("Uvicorn running")) resolve();
        else console.log(String(d).slice(-200));
      });
      server.on("exit", () => reject(Error("server stopped")));
      server.on("error", reject);
    });
    browser = await chromium.launch({ channel: "chrome", headless: true });
    const errors = [];
    async function widths(page, label) {
      for (const width of [320, 390, 834, 1366, 1920]) {
        await page.setViewportSize({ width, height: 900 });
        await page.waitForTimeout(100);
        const actual = await page.evaluate(
          () => document.documentElement.scrollWidth,
        );
        if (label === "orders") {
          const boxes = await page
            .locator(".orderEntry")
            .evaluateAll((rows) =>
              rows.map((row) =>
                [".orderPrice", ".orderStatus"].map(
                  (sel) => row.querySelector(sel).getBoundingClientRect().right,
                ),
              ),
            );
          for (let index = 0; index < 2; index++)
            if (
              Math.max(...boxes.map((b) => b[index])) -
                Math.min(...boxes.map((b) => b[index])) >
              1
            )
              errors.push(
                "تراز ردیف سفارش " + width + " " + JSON.stringify(boxes),
              );
        }
        if (actual !== width)
          errors.push(label + " " + width + " => " + actual);
      }
      console.log("checked", label);
    }
    const owner = await browser.newPage();
    const login = async (p, user) => {
      await p.goto(origin);
      await p.fill("input[name=username]", user);
      await p.fill("input[name=password]", password);
      await p.click("form button[type=submit]");
    };
    await login(owner, "owner");
    await owner.locator(".railNav [data-id=users]").click();
    await owner.locator("#memberRows").waitFor();
    for (const username of ["member", "owner"]) {
      const p = username === "owner" ? owner : await browser.newPage();
      p.setDefaultTimeout(9000);
      p.on("pageerror", (e) => {
        errors.push(e.message);
        console.log(e.message);
      });
      p.on("console", (m) => {
        if (m.type() === "error") console.log(m.text().slice(0, 150));
      });
      if (username === "member") {
        await p.goto(origin);
        await p.locator("form").waitFor();
        await widths(p, "login");
        await require("./compare-login.cjs")(browser, p);
        await p.click("[data-a=authTab][data-id=register]");
        await p.fill("input[name=username]", "newmember");
        await p.fill("input[name=password]", password);
        await p.fill("input[name=fullName]", "عضو آزمایشی");
        await p.fill("input[name=phone]", "09123456789");
        await p.click("form button[type=submit]");
        await p.locator("#view-pending").waitFor();
        await widths(p, "pending");
        await owner.reload();
        await owner.click("[data-a=allow]");
        await Promise.all([
          owner.waitForResponse((r) => r.url().endsWith("/admin/decision")),
          owner.click("[data-a=accept]"),
        ]);
        if ((await p.request.get(origin + "/api/v1/data")).status() !== 403)
          throw Error("old session");
        await login(p, "newmember");
        await p.locator(".hero-card").first().waitFor();
      } else await p.reload();
      await p.waitForTimeout(600);
      console.log(
        username,
        (await p.locator("body").innerText()).slice(0, 160),
      );
      const click = async (a, id = "") =>
        p
          .locator(
            '[data-a="' + a + '"]' + (id ? '[data-id="' + id + '"]' : ""),
          )
          .first()
          .click();
      if (username === "member") {
        await widths(p, "home");
        await click("desk");
        await p.locator(".pvBoard").waitFor();
        await widths(p, "hub");
        await click("orders");
        await p.locator(".ordersWrap").waitFor();
        await click("home");
        await click("go", "config");
        await p.locator(".type-tab-card.active").waitFor();
        await p.locator(".plan-card [data-a=checkout]").first().click();
        await click("paymentMethod","card");
        await p.selectOption("#pvOnline select","card");
        await p.check("#pvOnline input[type=checkbox]");
        await p.click("#pvOnline button[type=submit]");
        await p.locator("input[name=tracking]").waitFor();
        await widths(p, "payment");
        await p.fill("input[name=tracking]", "tracking-test");
        await p.fill("input[name=last4]", "1234");
        await p.setInputFiles("input[type=file]", {
          name: "proof.png",
          mimeType: "image/png",
          buffer: await p.screenshot(),
        });
        await p.click("#pvOnline button[type=submit]");
        await p.locator(".orderEntry").waitFor();
        async function postAs(page, path, body) {
          const res = await page.request.post(origin + "/api/v1/" + path, {
            headers: { origin, "X-PV": "1" },
            data: body,
          });
          if (!res.ok()) throw Error(path + " " + res.status());
          return res.json();
        }
        const data = await (
          await p.request.get(origin + "/api/v1/data")
        ).json();
        global.cardOrder = data.orders[0].id;
        const amount = 12513097000;
        await postAs(owner, "admin/credit", {
          uid: data.orders[0].uid,
          delta: amount,
          reason: "آزمون چیدمان",
          idem: crypto.randomUUID(),
        });
        await postAs(owner, "admin/resources", {
          kind: "plan",
          id: "long",
          title: "نام طولانی سرویس آزمایشی برای بررسی جایگاه مبلغ و وضعیت",
          price: amount,
        });
        await postAs(p, "quotes", {
          plan: "long",
          rules: "1",
          method: "wallet",
          idem: crypto.randomUUID(),
        });
        await p.reload();
        await p.locator(".orderEntry").nth(1).waitFor();
        await widths(p, "orders");
        await click("invoice");
        await p.locator("dialog[open]").waitFor();
        await widths(p, "invoice");
        global.member = p;
      } else {
        await widths(p, "owner");
        await click("ownerPage", "telegram");
        await p.locator("[data-a=botTab]").first().waitFor();
        await click("botTab","sales");
        await widths(p, "salesBot");
        await click("botTab", "backup");
        await widths(p, "backupBot");
        await click("ownerPage", "admin");
        await p.locator("#chartCard .dataLine").waitFor();
        await require("./compare-owner.cjs")(browser,p);
        await click("plotStyle", "bar");
        await p.locator("#chartCard .salesBar:not([height='0'])").first().waitFor();
        await p.locator("#chartKind").selectOption("count");
        for (const [section,selector] of [["services",".opsMain[data-section=services] #ownerContent > :first-child"],["lessons",".pvManager"],["automation","#policyForm"],["crisis","#policyForm"],["backup","#ownerContent .glass"]]) {
          await click("ownerPage",section);
          await p.locator(selector).first().waitFor();
        }
        await click("ownerPage","panels");
        await click("addWui");
        await p.locator('dialog input[name=token][type=password]').waitFor();
        await p.keyboard.press("Escape");
        await click("ownerPage", "catalog");
        for (const category of ["config", "panel"]) {
          await click("catalogTab", category);
          const samples = p.locator(".catalogGrid .product").filter({
            has: p.getByText(category === "panel" ? "کانفیگ استاندارد" : "استاندارد", {exact:true})
          }).first();
          if (await samples.locator(".productPlans > div").count() !== 3)
            throw Error("سه نمونه برای دسته " + category);
          await samples.locator(".productPlans button").first().click();
          const editor = p.locator("#pvOnline");
          await editor.locator("[name=price]").waitFor();
          for (const width of [390, 1366]) {
            await p.setViewportSize({width, height: 768});
            for (const step of await editor.locator(".catalogSteps button").all()) {
              await step.click();
              const fits = await p.locator("dialog").evaluate(d =>
                d.scrollWidth <= d.clientWidth + 1 && d.scrollHeight <= d.clientHeight + 1);
              if (!fits) throw Error("ابعاد فرم پلن " + width + " " + await step.textContent());
            }
          }
          if (await editor.locator(".catalogFields > :not(.catalogPane)").count()) throw Error("فیلد بیرون از برگه‌ها");
          await editor.locator(".catalogSteps button").first().click();
          if (await editor.locator("[name=enabled]").isChecked()) throw Error("نمونه فعال است");
          await editor.getByText("نمایش و قوانین", {exact:true}).click();
          await editor.locator("[name=faq]").waitFor();
          await editor.locator("[name=faq]").fill("آزمون ویرایش");
          await editor.locator("[type=submit]").click();
          await p.locator("dialog").waitFor({state:"hidden"});
          await click("catalogTab", category);
          await samples.locator(".productPlans button").first().click();
          await p.getByText("نمایش و قوانین", {exact:true}).click();
          if (await editor.locator("[name=faq]").inputValue() !== "آزمون ویرایش")
            throw Error("ویرایش نمونه ذخیره نشد");
          await p.keyboard.press("Escape");
        }
        await click("resource", "plan");
        await p.locator("#pvOnline").waitFor();
        await p.keyboard.press("Escape");
        await click("ownerPage", "finance");
        for (const phase of ["approve", "deliver"]) {
          await click("orderDetails", global.cardOrder);
          await p
            .locator('[data-id="' + phase + "/" + global.cardOrder + '"]')
            .first()
            .click();
          if (phase === "deliver")
            await p.fill("textarea[name=direct]", "test-service");
          await p.click("#pvOnline button[type=submit]");
          await p.waitForTimeout(600);
        }
        await global.member.reload();
        await global.member.locator("[data-a=desk]").first().click();
        await global.member.locator("[data-a=pvService]").first().click();
        await global.member.locator("[data-a=reveal]").first().click();
        await global.member
          .getByText("test-service", { exact: true })
          .first()
          .waitFor();
        // A reseller's panel made elsewhere: what the owner types is what the member sees.
        await p.keyboard.press("Escape");
        await click("ownerPage", "services");
        const uid = (await (await global.member.request.get(origin + "/api/v1/data")).json()).orders[0].uid;
        await p.evaluate((id) => {
          const b = document.createElement("button");
          Object.assign(b.dataset, { a: "grant", id });
          document.querySelector("#ownerContent").append(b);
          b.click();
        }, uid);
        await click("grantMode", "panel");
        const given = { title: "پنل نماینده", address: "https://panel.example.test/login", login: "reseller1", secret: "pass-word-1", note: "سقف 50 کاربر\nhttps://help.example.test" };
        for (const [name, value] of Object.entries(given)) await p.locator(`#pvOnline [name=${name}]`).fill(value);
        const section = await p.locator("#pvOnline [name=type] option:not([disabled])").first().textContent();
        await p.locator("#pvOnline [name=type]").selectOption({ label: section });
        await p.locator("#pvOnline [name=gb]").fill("۲٫۴۵");
        await p.locator("#pvOnline [name=gbUnit]").selectOption({ label: "ترابایت" });
        if (process.env.SHOTS) await p.screenshot({ path: process.env.SHOTS + "/section.png" });
        for (const width of [390, 1366]) {
          await p.setViewportSize({ width, height: 768 });
          if (await p.locator("dialog[open]").evaluate((d) => d.scrollWidth > d.clientWidth + 1)) throw Error("ابعاد فرم پنل " + width);
          if (process.env.SHOTS) await p.screenshot({ path: process.env.SHOTS + "/grant-" + width + ".png" });
        }
        await p.click("#pvOnline button[type=submit]");
        await p.locator("[data-a=grantDone]").waitFor();
        await global.member.goto(origin);
        await global.member.locator("[data-a=desk]").first().click();
        const own = (await (await global.member.request.get(origin + "/api/v1/data")).json()).services.find((s) => s.kind === "panel");
        if (!own.type) throw Error("دسته‌بندی ثبت نشد");
        if (own.capacity !== Math.round(2508.8 * 1024 ** 3)) throw Error("حجم اعشاری " + own.capacity);
        if (own.ends) throw Error("پنل نباید پایان داشته باشد");
        await global.member.getByText("2.45 ترابایت").first().waitFor();
        await global.member.evaluate((id) => {
          const b = document.createElement("button");
          Object.assign(b.dataset, { a: "reveal", id });
          document.querySelector("[data-a=desk]").after(b);
          b.click();
        }, own.id);
        await global.member.getByText("ورود به پنل", { exact: true }).waitFor();
        const seen = await global.member.locator("dialog[open]").innerText();
        for (const value of [given.address, given.login, given.secret, ...given.note.split("\n")])
          if (!seen.includes(value)) throw Error("در صفحهٔ کاربر نیست: " + value);
        if (process.env.SHOTS) await global.member.screenshot({ path: process.env.SHOTS + "/member-panel.png" });
        // The owner moves it to another section later on.
        await p.reload();
        await click("manage", own.id);
        const at = p.locator("#pvOnline [name=type]");
        if ((await at.inputValue()) !== own.type) throw Error("دستهٔ فعلی در فرم مدیریت نیست");
        if (process.env.SHOTS) await p.screenshot({ path: process.env.SHOTS + "/manage.png" });
        const other = await at.locator("option:not(:checked)").first().getAttribute("value");
        await at.selectOption(other);
        await Promise.all([p.waitForResponse((r) => r.url().endsWith("/type") && r.ok()), p.click("#pvOnline button[type=submit]")]);
        await p.waitForTimeout(800);
        await click("archiveService", own.id);
        if (process.env.SHOTS) await p.screenshot({ path: process.env.SHOTS + "/remove.png" });
        await Promise.all([p.waitForResponse((r) => r.url().endsWith("/remove") && r.ok()), p.click("#pvOnline button[type=submit]")]);
        await p.waitForTimeout(800);
        if (await p.locator(`[data-a=archiveService][data-id="${own.id}"]`).count()) throw Error("سرویس حذف نشد");
      }
    }
    if (errors.length) throw Error(errors.join(", "));
  } finally {
    if (browser) await browser.close();
    server.kill();
  }
})().catch((e) => {
  console.error(e.message.slice(0, 2000));
  process.exitCode = 1;
});
