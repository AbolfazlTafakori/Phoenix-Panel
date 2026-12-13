const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

module.exports = async function compareOwner(browser, online) {
  const root = path.resolve(__dirname, "..");
  const folder = path.join(root, "storage", "visual");
  fs.mkdirSync(folder, {recursive:true});
  const reference = await browser.newPage();
  try {
    await reference.goto(pathToFileURL(path.join(root,"reference","Phoenix-Verify-Redline.html")).href);
    await reference.locator("#login input[name=username]").fill("admin");
    await reference.locator("#login input[name=password]").fill("Desk-6274");
    await reference.locator("#login button[type=submit]").click();
    await reference.locator("#chartCard").waitFor();
    await online.locator("#chartCard").waitFor();
    for (const width of [390,1366]) {
      const layouts = [];
      for (const [label,page] of [["reference",reference],["online",online]]) {
        await page.setViewportSize({width,height:900});
        await page.emulateMedia({reducedMotion:"reduce"});
        await page.evaluate(()=>document.fonts.ready);
        await page.screenshot({path:path.join(folder,`owner-${label}-${width}.png`),animations:"disabled"});
        layouts.push(await page.evaluate(()=>Object.fromEntries([".ops",".opsBar",".opsMain",".railNav","#chartCard","#peopleCard"].map(s=>{
          const {x,y,width,height}=document.querySelector(s).getBoundingClientRect();
          return [s,{x,y,width,height}];
        }))));
      }
      fs.writeFileSync(path.join(folder,`owner-layout-${width}.json`),JSON.stringify({reference:layouts[0],online:layouts[1]},null,2));
      for (const selector of [".opsBar",".opsMain","#chartCard","#peopleCard"]) {
        for (const prop of (selector.endsWith("Card") ? ["x","y","width"] : ["x","width"])) {
          if (Math.abs(layouts[0][selector][prop]-layouts[1][selector][prop])>1)
            throw Error(`Redline owner layout mismatch: ${width}px ${selector} ${prop}`);
        }
      }
    }
  } finally {await reference.close();}
};
