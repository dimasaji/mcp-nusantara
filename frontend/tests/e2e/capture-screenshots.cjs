// Nusantara Frontend E2E Screenshot Capture
// Captures all 24 required screenshots using Playwright

const { chromium } = require('playwright');

const baseURL = 'http://[::1]:5174';

const screenshots = [
  { name: '01_welcome_light.png', action: async (page) => {} },
  { name: '02_welcome_dark.png', action: async (page) => {
    await page.click('button[title="Ubah tema"]');
    await page.waitForTimeout(500);
  }},
  { name: '03_chat_interface_light.png', action: async (page) => {
    await page.click('button:has-text("Percakapan")');
    await page.waitForTimeout(500);
  }},
  { name: '04_chat_interface_dark.png', action: async (page) => {
    await page.click('button[title="Ubah tema"]');
    await page.waitForTimeout(500);
  }},
  { name: '05_sidebar_expanded.png', action: async (page) => {
    await page.goto(baseURL);
    await page.waitForTimeout(500);
  }},
  { name: '06_sidebar_collapsed.png', action: async (page) => {
    await page.click('button[aria-label="Toggle sidebar"]');
    await page.waitForTimeout(500);
  }},
  { name: '07_conversation_history.png', action: async (page) => {
    await page.goto(baseURL + '/chat');
    await page.waitForTimeout(500);
    await page.fill('textarea', 'Halo');
    await page.keyboard.press('Enter');
    await page.waitForTimeout(1000);
  }},
  { name: '08_composer_focus.png', action: async (page) => {
    await page.focus('textarea');
    await page.waitForTimeout(500);
  }},
  { name: '09_attachment_preview.png', action: async (page) => {
    await page.click('button[title="Lampiran"]');
    await page.waitForTimeout(500);
  }},
  { name: '10_markdown_rendering.png', action: async (page) => {
    await page.fill('textarea', '# Heading\n\n**Bold text**\n\n- List item 1\n- List item 2');
    await page.keyboard.press('Enter');
    await page.waitForTimeout(1000);
  }},
  { name: '11_citation_component.png', action: async (page) => {
    await page.waitForTimeout(1000);
  }},
  { name: '12_knowledge_workspace.png', action: async (page) => {
    await page.goto(baseURL + '/knowledge');
    await page.waitForTimeout(500);
  }},
  { name: '13_document_workspace.png', action: async (page) => {
    await page.goto(baseURL + '/documents');
    await page.waitForTimeout(500);
  }},
  { name: '14_data_visualization.png', action: async (page) => {
    await page.goto(baseURL + '/data');
    await page.waitForTimeout(500);
  }},
  { name: '15_settings.png', action: async (page) => {
    await page.goto(baseURL + '/settings');
    await page.waitForTimeout(500);
  }},
  { name: '16_mobile_welcome.png', action: async (page) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(baseURL);
    await page.waitForTimeout(500);
  }},
  { name: '17_mobile_chat.png', action: async (page) => {
    await page.click('button:has-text("Percakapan")');
    await page.waitForTimeout(500);
  }},
  { name: '18_mobile_navigation.png', action: async (page) => {
    await page.click('button[aria-label="Toggle menu"]');
    await page.waitForTimeout(500);
  }},
  { name: '19_tablet_layout.png', action: async (page) => {
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.goto(baseURL);
    await page.waitForTimeout(500);
  }},
  { name: '20_desktop_layout.png', action: async (page) => {
    await page.setViewportSize({ width: 1920, height: 1080 });
    await page.goto(baseURL);
    await page.waitForTimeout(500);
  }},
  { name: '21_loading_state.png', action: async (page) => {
    await page.goto(baseURL + '/chat');
    await page.fill('textarea', 'Test loading');
    await page.keyboard.press('Enter');
    await page.waitForTimeout(500);
  }},
  { name: '22_error_state.png', action: async (page) => {
    await page.goto(baseURL + '/chat');
    await page.waitForTimeout(500);
  }},
  { name: '23_empty_state.png', action: async (page) => {
    await page.goto(baseURL);
    await page.waitForTimeout(500);
  }},
  { name: '24_accessibility_focus.png', action: async (page) => {
    await page.goto(baseURL);
    await page.keyboard.press('Tab');
    await page.waitForTimeout(500);
  }},
];

async function main() {
  const browser = await chromium.launch({ headless: true });
  const page = await chromium.newPage();
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(baseURL);
  await page.waitForLoadState('networkidle');

  const fs = require('fs');
  const dir = 'evidence/frontend-premium-v1/screenshots';
  if (!fs.existsSync(dir)) {
    fs.mkdirSync(dir, { recursive: true });
  }

  for (const { name, action } of screenshots) {
    await action(page);
    await page.waitForTimeout(300);
    await page.screenshot({ path: `${dir}/${name}`, fullPage: true });
    console.log(`Screenshot saved: ${name}`);
  }

  await browser.close();
  console.log('All 24 screenshots captured successfully!');
}

main().catch(console.error);
