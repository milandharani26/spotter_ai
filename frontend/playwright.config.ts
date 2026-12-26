import { defineConfig } from '@playwright/test'

/**
 * End-to-end tests run against the real dev stack (Django on :8000, Vite on
 * :5173) and the real public APIs. Start both with `make dev` first.
 * Locally they use the installed Google Chrome; in CI set PW_CHANNEL=chromium
 * after `npx playwright install chromium`.
 */
export default defineConfig({
  testDir: './e2e',
  timeout: 90_000,
  expect: { timeout: 60_000 },
  reporter: 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5173',
    channel: process.env.PW_CHANNEL ?? 'chrome',
    viewport: { width: 1440, height: 900 },
    timezoneId: 'America/Chicago',
  },
})
