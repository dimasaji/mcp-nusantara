import {defineConfig} from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  testMatch: 'g7-dafduk24-chat.spec.ts',
  use: {
    baseURL: 'http://127.0.0.1:5180',
    headless: true,
  },
  reporter: 'list',
});
