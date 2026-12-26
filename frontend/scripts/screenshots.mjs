/**
 * Regenerates the README screenshots from the running dev stack.
 *   make dev            # in another terminal
 *   npm run screenshots
 */
import { chromium } from '@playwright/test'
import { mkdir } from 'node:fs/promises'

const BASE_URL = process.env.E2E_BASE_URL ?? 'http://localhost:5173'
const OUT = new URL('../../docs/screenshots/', import.meta.url).pathname
await mkdir(OUT, { recursive: true })

const browser = await chromium.launch({ channel: process.env.PW_CHANNEL ?? 'chrome' })
const context = { timezoneId: 'America/Chicago' }

async function planned(page) {
  await page.goto(BASE_URL)
  await page.getByRole('button', { name: 'Plan route' }).click()
  await page.getByText('+0h').waitFor({ timeout: 90_000 })
  await page.waitForTimeout(1200) // tiles + fitBounds animation
}

const desktop = await browser.newPage({ ...context, viewport: { width: 1440, height: 900 } })
await desktop.goto(BASE_URL)
await desktop.waitForTimeout(1200)
await desktop.screenshot({ path: `${OUT}empty-state.png` })

await planned(desktop)
await desktop.screenshot({ path: `${OUT}plan.png` })

const slider = desktop.getByRole('slider', { name: 'Hours after departure' })
await slider.focus()
await desktop.keyboard.press('End')
await desktop.locator('aside').evaluate((el) => (el.scrollTop = el.scrollHeight))
await desktop.waitForTimeout(600)
await desktop.screenshot({ path: `${OUT}forecast-48h.png` })

// Open a checkpoint popup on the recommended route.
const marker = desktop.locator('path.leaflet-interactive[stroke-width="2"]').nth(5)
await marker.click()
await desktop.locator('.leaflet-popup').waitFor()
await desktop.waitForTimeout(300)
await desktop.screenshot({ path: `${OUT}checkpoint-popup.png` })

const mobile = await browser.newPage({
  ...context,
  viewport: { width: 390, height: 844 },
  isMobile: true,
  hasTouch: true,
})
await planned(mobile)
await mobile.evaluate(() => window.scrollTo(0, 0))
await mobile.waitForTimeout(400)
await mobile.screenshot({ path: `${OUT}mobile.png` })

await browser.close()
console.log(`Screenshots written to ${OUT}`)
