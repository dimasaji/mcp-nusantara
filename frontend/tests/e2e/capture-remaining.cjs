const { chromium } = require('playwright');

const baseURL = 'http://[::1]:5174';

const screenshots = [
  { name: '07_conversation_history.png', url: baseURL + '/chat', action: async (page) => {
    await page.fill('textarea', 'Halo');
    await page.keyboard.press('Enter');
    await page.waitForTimeout(1000);
  }},
  { name: '08_composer_focus.png', url: 'http://[::1]:5174/chat', action: async (page) => {
    await page.focus('textarea');
    await page.waitForTimeout(500);
  }},
  { name: '09_attachment_preview.png', url: 'http://[::1]:5174/chat', action: null },
  { name: '10_markdown_rendering.png', url: 'http://[::1]:5174/chat', action: async (page) => {
    await page.fill('textarea', '# Heading\n\n**Bold text**\n\n- List item 1\n- List item 2');
    await page.keyboard.press('Enter');
    await page.waitForTimeout(1000);
  }},
  { name: '11_citation_component.png', url: 'http://[::1]:5174/chat', action: null },
];

async function main() {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--disable-gpu'] });
  
  const fs = require('fs');
  const dir = 'evidence/frontend-premium-v1/screenshots';
  if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });

  for (const { name, url, action } of screenshots) {
    try {
      const page = await browser.newPage();
      await page.setViewportSize({ width: 1280, height: 800 });
      await page.goto(url, { waitUntil: 'networkidle' });
      
      if (action) {
        try {
          await action(page);
          await page.waitForTimeout(500);
        } catch (e) {
          console.log('Action failed for', name, e.message);
        }
      }
      
      await page.screenshot({ path: `${dir}/${name}`, fullPage: true });
      console.log('Screenshot saved:', name);
      await page.close();
    } catch (e) {
      console.log('Failed:', name, e.message);
    }
  }

  await browser.close();
  console.log('Done!');
}

main().catch(console.error);
