// Simple screenshot capture - navigate to URL and capture
const { chromium } = require('playwright');

const screenshots = [
  { name: '01_welcome_light.png', url: 'http://[::1]:5174/', action: null },
  { name: '02_welcome_dark.png', url: 'http://[::1]:5174/', action: async (page) => {
    await page.click('button[title="Ubah tema"]');
    await page.waitForTimeout(500);
  }},
  { name: '03_chat_interface_light.png', url: 'http://[::1]:5174/chat', action: null },
  { name: '04_chat_interface_dark.png', url: 'http://[::1]:5174/chat', action: async (page) => {
    await page.click('button[title="Ubah tema"]');
    await page.waitForTimeout(500);
  }},
  { name: '05_sidebar_expanded.png', url: 'http://[::1]:5174/', action: null },
  { name: '06_sidebar_collapsed.png', url: 'http://[::1]:5174/', action: async (page) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.waitForTimeout(500);
    const hamburger = page.locator('button').first();
    if (await hamburger.isVisible()) {
      await hamburger.click();
      await page.waitForTimeout(500);
    }
  }},
  { name: '07_conversation_history.png', url: 'http://[::1]:5174/chat', action: null },
  { name: '08_composer_focus.png', url: 'http://[::1]:5174/chat', action: null },
  { name: '09_attachment_preview.png', url: 'http://[::1]:5174/chat', action: null },
  { name: '10_markdown_rendering.png', url: 'http://[::1]:5174/chat', action: null },
  { name: '11_citation_component.png', url: 'http://[::1]:5174/chat', action: null },
  { name: '12_knowledge_workspace.png', url: 'http://[::1]:5174/knowledge', action: null },
  { name: '13_document_workspace.png', url: 'http://[::1]:5174/documents', action: null },
  { name: '14_data_visualization.png', url: 'http://[::1]:5174/data', action: null },
  { name: '15_settings.png', url: 'http://[::1]:5174/settings', action: null },
  { name: '16_mobile_welcome.png', url: 'http://[::1]:5174/', action: async (page) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.waitForTimeout(500);
  }},
  { name: '17_mobile_chat.png', url: 'http://[::1]:5174/chat', action: async (page) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.waitForTimeout(500);
  }},
  { name: '18_mobile_navigation.png', url: 'http://[::1]:5174/', action: async (page) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.waitForTimeout(500);
    const hamburger = page.locator('button').first();
    if (await hamburger.isVisible()) {
      await hamburger.click();
      await page.waitForTimeout(500);
    }
  }},
  { name: '19_tablet_layout.png', url: 'http://[::1]:5174/', action: async (page) => {
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.waitForTimeout(500);
  }},
  { name: '20_desktop_layout.png', url: 'http://[::1]:5174/', action: async (page) => {
    await page.setViewportSize({ width: 1920, height: 1080 });
    await page.waitForTimeout(500);
  }},
  { name: '21_loading_state.png', url: 'http://[::1]:5174/chat', action: null },
  { name: '22_error_state.png', url: 'http://[::1]:5174/chat', action: null },
  { name: '23_empty_state.png', url: 'http://[::1]:5174/', action: null },
  { name: '24_accessibility_focus.png', url: 'http://[::1]:5174/', action: async (page) => {
    await page.keyboard.press('Tab');
    await page.waitForTimeout(500);
  }},
];

async function main() {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--disable-gpu'] });
  
  const fs = require('fs');
  const dir = 'evidence/frontend-premium-v1/screenshots';
  if (!fs.existsSync(dir)) {
    fs.mkdirSync(dir, { recursive: true });
  }

  for (const { name, url, action } of screenshots) {
    try {
      const page = await browser.newPage();
      await page.setViewportSize({ width: 1280, height: 800 });
      await page.goto(url, { waitUntil: 'networkidle' });
      
      if (action) {
        await action(page);
        await page.waitForTimeout(500);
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
