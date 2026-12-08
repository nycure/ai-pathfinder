import fs from 'node:fs';
import { defineConfig, devices } from '@playwright/test';

process.env.NO_PROXY = '127.0.0.1,localhost';
process.env.no_proxy = '127.0.0.1,localhost';

const browserCandidates = [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
];
const detectedExecutable = browserCandidates.find((p) => fs.existsSync(p));
const useExternalServer = process.env.E2E_EXTERNAL_SERVER === '1';

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:3100',
    deviceScaleFactor: process.env.CAPTURE_UI_FIG5_2_PATH ? 2 : 1,
    trace: 'on-first-retry',
    launchOptions: {
      ...(detectedExecutable ? { executablePath: detectedExecutable } : {}),
      args: ['--no-sandbox', '--disable-gpu', '--proxy-bypass-list=127.0.0.1,localhost'],
    },
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  ...(useExternalServer
    ? {}
    : {
        webServer: {
          command: 'node e2e/start-e2e-env.mjs',
          url: 'http://127.0.0.1:3100/login',
          reuseExistingServer: true,
          stdout: 'ignore',
          stderr: 'ignore',
          timeout: 120000,
        },
      }),
});
