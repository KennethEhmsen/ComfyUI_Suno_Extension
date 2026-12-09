// Thumbnails for ComfyUI's template browser: example_workflows/<name>.jpg next to each <name>.json.
// Needs a running ComfyUI with this pack installed, and Node.js with Playwright:
//   node tools/make_thumbnails.js [http://127.0.0.1:8188]
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

(async () => {
  const url = process.argv[2] || 'http://127.0.0.1:8188';
  const dir = path.join(__dirname, '..', 'example_workflows');
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1270, height: 1010 }, colorScheme: 'dark' });
  await page.goto(url, { waitUntil: 'networkidle' });
  await page.waitForFunction(() => window.app && window.app.graph, null, { timeout: 60000 });
  await page.waitForTimeout(2000);
  await page.evaluate(async () => {
    try { await window.app.extensionManager.setting.set('Comfy.Minimap.Visible', false); } catch (e) { /* older frontends */ }
  });
  for (const file of fs.readdirSync(dir).filter((f) => f.endsWith('.json')).sort()) {
    const data = JSON.parse(fs.readFileSync(path.join(dir, file), 'utf8'));
    await page.evaluate(async (d) => { await window.app.loadGraphData(d); }, data);
    await page.waitForTimeout(800);
    await page.mouse.click(600, 990);
    await page.keyboard.press('.'); await page.waitForTimeout(300); await page.evaluate(async () => { try { await window.app.extensionManager.command.execute('Comfy.Canvas.FitView'); } catch (e) {} });
    await page.waitForTimeout(800);
    const out = path.join(dir, file.replace(/\.json$/, '.jpg'));
    await page.screenshot({ path: out, type: 'jpeg', quality: 80, clip: { x: 70, y: 110, width: 1200, height: 840 } });
    console.log('wrote', path.relative(process.cwd(), out));
  }
  await browser.close();
})();
