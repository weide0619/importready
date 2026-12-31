import { defineConfig } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
const baseURL = 'http://127.0.0.1:8428';
export default defineConfig({
  testDir: 'e2e',
  workers: 1,
  use: {
    baseURL,
    channel: process.platform === 'win32' ? 'chrome' : undefined,
    viewport: { width: 1440, height: 1000 },
  },
  webServer: {
    command: 'python -m uvicorn app.main:app --app-dir backend --port 8428',
    cwd: '..',
    url: baseURL,
    env: { IMPORTREADY_DB: join(tmpdir(), randomUUID() + '.db') },
  },
});
