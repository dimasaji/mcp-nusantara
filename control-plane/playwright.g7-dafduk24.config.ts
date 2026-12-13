import {defineConfig} from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  testMatch: 'g7-dafduk24-chat.spec.ts',
  use: {
    baseURL: 'http://127.0.0.1:8999',
    headless: true,
  },
  webServer: {
    command: 'cd /data/workspace/mcp-nusantara && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8999',
    url: 'http://127.0.0.1:8999/v1/health',
    timeout: 60000,
    reuseExistingServer: false,
  },
  reporter: 'list',
});
