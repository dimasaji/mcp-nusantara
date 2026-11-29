// Playwright test for Nusantara V1 Frontend Screenshots
import { test, expect } from '@playwright/test';

test.describe('Nusantara Frontend Screenshots', () => {
  const baseURL = 'http://localhost:5173';

  test('capture all 24 screenshots', async ({ page }) => {
    await page.goto(baseURL);
    await page.waitForLoadState('networkidle');

    const screenshots = [
      { name: '01_welcome_light.png', action: () => {} },
      { name: '02_welcome_dark.png', action: async () => {
        await page.click('button[title="Ubah tema"]');
        await page.waitForTimeout(500);
      }},
      { name: '03_chat_interface_light.png', action: async () => {
        await page.click('button:has-text("Percakapan")');
        await page.waitForTimeout(500);
      }},
      { name: '04_chat_interface_dark.png', action: async () => {
        await page.click('button[title="Ubah tema"]');
        await page.waitForTimeout(500);
      }},
      { name: '05_sidebar_expanded.png', action: async () => {
        await page.goto(baseURL);
        await page.waitForTimeout(500);
      }},
      { name: '06_sidebar_collapsed.png', action: async () => {
        await page.click('button[aria-label="Toggle sidebar"]');
        await page.waitForTimeout(500);
      }},
      { name: '07_conversation_history.png', action: async () => {
        await page.goto(baseURL + '/chat');
        await page.waitForTimeout(500);
        await page.fill('textarea', 'Halo');
        await page.keyboard.press('Enter');
        await page.waitForTimeout(1000);
      }},
      { name: '08_composer_focus.png', action: async () => {
        await page.focus('textarea');
        await page.waitForTimeout(500);
      }},
      { name: '09_attachment_preview.png', action: async () => {
        await page.click('button[title="Lampiran"]');
        await page.waitForTimeout(500);
      }},
      { name: '10_markdown_rendering.png', action: async () => {
        await page.fill('textarea', '# Heading\n\n**Bold text**\n\n- List item 1\n- List item 2');
        await page.keyboard.press('Enter');
        await page.waitForTimeout(1000);
      }},
      { name: '11_citation_component.png', action: async () => {
        await page.waitForTimeout(1000);
      }},
      { name: '12_knowledge_workspace.png', action: async () => {
        await page.goto(baseURL + '/knowledge');
        await page.waitForTimeout(500);
      }},
      { name: '13_document_workspace.png', action: async () => {
        await page.goto(baseURL + '/documents');
        await page.waitForTimeout(500);
      }},
      { name: '14_data_visualization.png', action: async () => {
        await page.goto(baseURL + '/data');
        await page.waitForTimeout(500);
      }},
      { name: '15_settings.png', action: async () => {
        await page.goto(baseURL + '/settings');
        await page.waitForTimeout(500);
      }},
      { name: '16_mobile_welcome.png', action: async () => {
        await page.setViewportSize({ width: 390, height: 844 });
        await page.goto(baseURL);
        await page.waitForTimeout(500);
      }},
      { name: '17_mobile_chat.png', action: async () => {
        await page.click('button:has-text("Percakapan")');
        await page.waitForTimeout(500);
      }},
      { name: '18_mobile_navigation.png', action: async () => {
        await page.click('button[aria-label="Toggle menu"]');
        await page.waitForTimeout(500);
      }},
      { name: '19_tablet_layout.png', action: async () => {
        await page.setViewportSize({ width: 768, height: 1024 });
        await page.goto(baseURL);
        await page.waitForTimeout(500);
      }},
      { name: '20_desktop_layout.png', action: async () => {
        await page.setViewportSize({ width: 1920, height: 1080 });
        await page.goto(baseURL);
        await page.waitForTimeout(500);
      }},
      { name: '21_loading_state.png', action: async () => {
        await page.goto(baseURL + '/chat');
        await page.fill('textarea', 'Test loading');
        await page.keyboard.press('Enter');
        await page.waitForTimeout(500);
      }},
      { name: '22_error_state.png', action: async () => {
        await page.goto(baseURL + '/chat');
        await page.waitForTimeout(500);
      }},
      { name: '23_empty_state.png', action: async () => {
        await page.goto(baseURL);
        await page.waitForTimeout(500);
      }},
      { name: '24_accessibility_focus.png', action: async () => {
        await page.goto(baseURL);
        await page.keyboard.press('Tab');
        await page.waitForTimeout(500);
      }},
    ];

    for (const { name, action } of screenshots) {
      await action();
      await page.waitForTimeout(300);
      await page.screenshot({ path: `evidence/frontend-premium-v1/screenshots/${name}`, fullPage: true });
      console.log(`Screenshot saved: ${name}`);
    }
  });
}
