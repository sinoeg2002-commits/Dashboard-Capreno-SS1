// Render a weekly-report HTML page (see weekly_report.py) to a JPEG, full-page.
// Usage: node weekly_screenshot.js <input.html> <output.jpg>
const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const [, , inputHtml, outputJpg] = process.argv;
  const browser = await chromium.launch();
  // Small initial viewport height so fullPage trims exactly to the content's
  // real height instead of leaving trailing whitespace (width matches the
  // page's fixed 1500px + padding .wrap element).
  const page = await browser.newPage({ viewport: { width: 1560, height: 100 }, deviceScaleFactor: 2 });
  await page.goto('file://' + path.resolve(inputHtml));
  await page.waitForTimeout(250);
  await page.screenshot({ path: outputJpg, type: 'jpeg', quality: 92, fullPage: true });
  await browser.close();
})();
