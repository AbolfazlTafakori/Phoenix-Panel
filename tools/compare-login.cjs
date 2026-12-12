const fs = require("node:fs"),
  path = require("node:path"),
  { pathToFileURL } = require("node:url");
module.exports = async function compareLogin(browser, online) {
  const root = path.resolve(__dirname, "..");
  const folder = path.join(root, "storage", "visual");
  fs.mkdirSync(folder, { recursive: true });
  const reference = await browser.newPage();
  try {
    await reference.goto(
      pathToFileURL(path.join(root, "reference", "Phoenix-Verify-Redline.html"))
        .href,
    );
    await reference.locator("form").first().waitFor();
    const selectors = [
      ".pvBar",
      ".authCard",
      ".authHeading",
      "[name=username]",
      "[name=password]",
      ".submitAuth",
    ];
    const results = [];
    for (const width of [390, 1366]) {
      const boxes = [];
      for (const [label, p] of [
        ["ref", reference],
        ["web", online],
      ]) {
        await p.emulateMedia({ reducedMotion: "reduce" });
        await p.setViewportSize({ width, height: 900 });
        await p.evaluate(() => document.fonts.ready);
        await p.addStyleTag({
          content:
            "*{animation-play-state:paused!important;transition:none!important} canvas{visibility:hidden!important}",
        });
        await p.screenshot({
          path: path.join(folder, label + "-" + width + ".png"),
          animations: "disabled",
        });
        boxes.push(
          await p.evaluate(
            (selectors) =>
              Object.fromEntries(
                selectors.map((s) => {
                  const el = document.querySelector(s),
                    r = el.getBoundingClientRect();
                  return [
                    s,
                    [r.x, r.y, r.width, r.height].map(
                      (v) => Math.round(v * 100) / 100,
                    ),
                  ];
                }),
              ),
            selectors,
          ),
        );
      }
      const deltas = Object.fromEntries(
        selectors.map((s) => [
          s,
          boxes[1][s].map(
            (v, i) => Math.round((v - boxes[0][s][i]) * 100) / 100,
          ),
        ]),
      );
      results.push({ width, deltas });
    }
    fs.writeFileSync(
      path.join(folder, "login-geometry.json"),
      JSON.stringify(results, null, 2),
    );
  } finally {
    await reference.close();
  }
};
