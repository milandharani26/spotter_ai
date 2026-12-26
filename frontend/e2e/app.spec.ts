import { expect, test } from '@playwright/test'

/**
 * Full-stack smoke test against the real APIs (OSRM, Open-Meteo).
 * Requires `make dev` to be running.
 */
test('plans Chicago → St. Louis end to end', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('Compare up to three routes')).toBeVisible()

  await page.getByRole('button', { name: 'Plan route' }).click()

  // Route cards with exactly one recommendation and its reason.
  await expect(page.getByText('Recommended', { exact: true })).toHaveCount(1)
  const cards = page.locator('aside button[aria-pressed]')
  expect(await cards.count()).toBeGreaterThanOrEqual(2)
  await expect(page.getByText(/^Why:/)).toBeVisible()

  // Map: route lines, risk-coloured checkpoint markers, origin/destination labels.
  await expect(page.locator('.leaflet-overlay-pane path.leaflet-interactive').first()).toBeVisible()
  expect(await page.locator('.leaflet-overlay-pane path').count()).toBeGreaterThan(20)
  await expect(page.locator('.leaflet-tooltip', { hasText: 'Chicago' })).toBeVisible()

  // Heatmap canvas renders once the forecast arrives.
  await expect(page.getByText('+0h')).toBeVisible()
  await expect(page.locator('canvas.leaflet-heatmap-layer')).toBeAttached()

  // Checkpoint popup.
  await page.locator('path.leaflet-interactive[stroke-width="2"]').nth(3).click()
  const popup = page.locator('.leaflet-popup')
  await expect(popup).toContainText('Mile')
  await expect(popup).toContainText('ETA')
  await expect(popup).toContainText('mph')
})

test('dragging the forecast slider makes no network requests', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Plan route' }).click()
  await expect(page.getByText('+0h')).toBeVisible()

  const requests: string[] = []
  page.on('request', (request) => requests.push(request.url()))

  const slider = page.getByRole('slider', { name: 'Hours after departure' })
  const box = (await slider.boundingBox())!
  await page.mouse.move(box.x + 4, box.y + box.height / 2)
  await page.mouse.down()
  for (let step = 1; step <= 20; step++) {
    await page.mouse.move(box.x + (box.width * step) / 20, box.y + box.height / 2)
  }
  await page.mouse.up()

  await expect(page.getByText('+48h')).toBeVisible()
  expect(requests.filter((url) => url.includes('/api/'))).toEqual([])
})

test('reports an unknown location against the input', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Destination', { exact: true }).fill('Qwxzyville Nowhere')
  await page.getByRole('button', { name: 'Plan route' }).click()
  await expect(page.getByLabel('Destination', { exact: true })).toHaveAttribute(
    'aria-invalid',
    'true',
  )
  await expect(page.getByText(/Couldn.t find/).first()).toBeVisible()
})
