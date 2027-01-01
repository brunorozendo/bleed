// Opens the fork's web editor on a sample, selects a layer, switches to Code mode and clicks the
// Compose tab. Prints the tab labels and the first lines of the code panel, and saves a screenshot.
// usage: node tab-check.mjs <base url> <out.png>   (PLAYWRIGHT_CORE and BLEED_CHROME name the tools)
const base = process.argv[2] || 'http://127.0.0.1:48995';
const out = process.argv[3] || 'tab-check.png';
const { chromium } = await import(process.env.PLAYWRIGHT_CORE || 'playwright-core');

const browser = await chromium.launch({
  executablePath: process.env.BLEED_CHROME,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
});
const page = await browser.newPage({ viewport: { width: 1500, height: 950 } });
const errors = [];
page.on('pageerror', (e) => errors.push(String(e)));
await page.goto(base + '/app?sample=showcase', { waitUntil: 'load' });
await page.waitForSelector('canvas', { timeout: 60000 });
await page.waitForTimeout(6000);
// Code mode, then every layer of the page: the panel shows the first selected one.
await page.keyboard.press('Alt+Shift+Digit4');
await page.waitForTimeout(800);
await page.keyboard.press('Control+KeyA');
await page.waitForTimeout(1500);
const tabs = await page.$$eval('.bd-codetabs .bd-tab, .bd-codetabs [role="tab"]', (els) => els.map((e) => e.textContent.trim()));
console.log('tabs:', JSON.stringify(tabs));
let code = '';
const tab = page.locator('.bd-codetabs >> text=Compose').first();
if (await tab.count()) {
  await tab.click();
  await page.waitForTimeout(1500);
  code = await page.$eval('.bd-code', (e) => e.textContent).catch(() => '');
}
console.log('code panel, first lines:\n' + code.split('\n').slice(0, 14).join('\n'));
console.log('has @Composable:', code.includes('@Composable'), ' has @Preview:', code.includes('@Preview('));
if (errors.length) console.log('page errors:', errors.slice(0, 3));
await page.screenshot({ path: out });
await browser.close();
process.exit(tabs.includes('Compose') && code.includes('@Composable') ? 0 : 1);
