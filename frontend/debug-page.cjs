const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--disable-gpu'] });
  const page = await browser.newPage();
  
  page.on('console', msg => {
    if (msg.type() === 'error') console.log('CONSOLE ERROR:', msg.text());
    if (msg.type() === 'warning') console.log('CONSOLE WARN:', msg.text());
  });
  
  page.on('pageerror', err => {
    console.log('PAGE ERROR:', err.message);
  });
  
  console.log('Navigating to http://[::1]:5174/...');
  await page.goto('http://[::1]:5174/', { waitUntil: 'networkidle' });
  await page.waitForTimeout(3000);
  
  const title = await page.title();
  console.log('PAGE TITLE:', title);
  
  const bodyText = await page.locator('body').textContent();
  console.log('BODY TEXT:', bodyText.substring(0, 500));
  
  const rootContent = await page.locator('#root').innerHTML();
  console.log('ROOT HTML length:', rootContent.length);
  console.log('ROOT HTML preview:', rootContent.substring(0, 500));
  
  await browser.close();
  console.log('DONE');
})();
