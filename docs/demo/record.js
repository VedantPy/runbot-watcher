// Record the demo: empty state -> settings popup -> sync -> bundles appear.
const { chromium } = require("playwright-core");

const pause = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", headless: true });
  const context = await browser.newContext({
    viewport: { width: 1000, height: 560 },
    colorScheme: "dark",
  });
  const page = await context.newPage();
  const fs = require("fs");
  const dir = process.argv[2];
  const frames = [];
  let recording = true;
  await page.goto("http://127.0.0.1:8799/");
  await page.waitForSelector("#sync");
  const capture = (async () => {  // continuous screenshots, with their real time
    while (recording) {
      const file = `${dir}/f${String(frames.length).padStart(4, "0")}.png`;
      try { await page.screenshot({ path: file, timeout: 5000 }); } catch (e) { console.log("skip frame", e.message.split("\n")[0]); continue; }
      frames.push({ file, t: Date.now() });
    }
  })();
  await pause(1500);
  await page.click("#open-settings");
  // display only (not saved): the demo polls a fake local runbot
  await page.evaluate(() => { document.getElementById("runbot_url").value = "https://runbot.odoo.com"; });
  await pause(2200);
  await page.click("#close-settings");
  await pause(700);
  await page.hover("#sync");
  await pause(500);
  await page.click("#sync");
  await page.waitForSelector(".bundle .s-ko");
  await page.evaluate(() => load());
  await pause(4500);
  recording = false;
  await capture;
  // ffmpeg concat list: each frame lasts until the next one
  const lines = frames.map((f, i) => `file '${f.file}'\nduration ${(((frames[i + 1] || f).t - f.t) / 1000 || 0.1).toFixed(3)}`);
  fs.writeFileSync(`${dir}/list.txt`, lines.join("\n") + `\nfile '${frames[frames.length - 1].file}'\n`);
  await context.close();
  await browser.close();
})();
