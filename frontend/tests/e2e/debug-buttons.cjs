const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--disable-gpu'] });
  const page = await browser.newPage();
  
  await page.goto('http://[::1]:5174/', { waitUntil: 'networkidle' });
  await page.waitForTimeout(2000);
  
  const buttons = await page.locator('button').all();
  console.log('Found', buttons.length, 'buttons');
  for (const btn of buttons) {
    const ariaLabel = await btn.getAttribute('aria-label');
    const title = await btn.getAttribute('title');
    const text = await btn.textContent();
    console.log('Button:', { ariaLabel, title, text: text.trim() });
  }
  
  await browser.close();
})();
